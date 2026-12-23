import academic
import chat_inbox
import chat_history
import student_dialogues
import social
"""Shared profile avatars, staff messenger and authenticated request context."""
import base64
import contextvars
import html
import io
import json
import os
import secrets
import shutil
import time
import warnings
from pathlib import Path
from urllib.parse import parse_qs
from PIL import Image, ImageOps, UnidentifiedImageError
import portal as p
import management as m
import owner_accounts
import disk_portal

REQUEST=contextvars.ContextVar('community_request',default=None)
MAX_AVATAR=5*1024*1024
Image.MAX_IMAGE_PIXELS=20_000_000

def setup():
    import campus
    import staff_style
    with p.database() as db:campus.setup(db);staff_style.setup(db)
    import appearance
    appearance.setup()
    import site_navigation,quick_commands
    site_navigation.setup()
    quick_commands.setup()
    with p.database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS profile_avatars(account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,image BLOB NOT NULL,updated INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS channel_messages(id INTEGER PRIMARY KEY,room TEXT NOT NULL,sender TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,nonce TEXT NOT NULL,UNIQUE(sender,nonce));
            CREATE INDEX IF NOT EXISTS channel_messages_room ON channel_messages(room,id);
            CREATE TABLE IF NOT EXISTS channel_reads(login TEXT NOT NULL,room TEXT NOT NULL,last_id INTEGER NOT NULL,PRIMARY KEY(login,room));
            CREATE TABLE IF NOT EXISTS resource_requests(login TEXT PRIMARY KEY,created INTEGER NOT NULL);
        """)
        chat_inbox.setup(db)
        student_dialogues.setup(db)
        social.setup(db)
        migrate_private_server_rooms(db)

def migrate_private_server_rooms(db):
    db.execute('CREATE TABLE IF NOT EXISTS server_dialogues(login TEXT PRIMARY KEY REFERENCES administrators(login) ON DELETE CASCADE,state TEXT NOT NULL,updated INTEGER NOT NULL)')
    last=None
    for row in db.execute("SELECT id,sender FROM channel_messages WHERE room='server' ORDER BY id").fetchall():
        sender=row['sender']
        if sender=='__server__':
            if last:db.execute('UPDATE channel_messages SET room=? WHERE id=?',('server:'+last,row['id']))
            last=None
        elif not sender.startswith('__'):
            last=sender;db.execute('UPDATE channel_messages SET room=? WHERE id=?',('server:'+sender,row['id']))
    # Old broadcasts remain separate from personal bot conversations.


def identity(env):
    who=disk_portal.principal(env)
    if who:return who
    if env.get('HTTP_HOST')!='disk.kab205.test':return None
    from http.cookies import SimpleCookie
    cookie=SimpleCookie()
    try:cookie.load(env.get('HTTP_COOKIE',''))
    except Exception:return None
    value=cookie.get(disk_portal.COOKIE)
    if not value:return None
    with p.database() as db:
        row=db.execute('SELECT kind,subject FROM disk_sessions WHERE token=? AND expires>?',(p.digest(value.value),time.time())).fetchone()
    return tuple(row) if row and disk_portal.valid(*row) else None

def allowed_origin(env):
    host=env.get('HTTP_HOST','').split(':')[0]
    port=env.get('HTTP_X_FORWARDED_PORT','')
    return env.get('HTTP_ORIGIN') in ('https://'+host,'https://'+host+':2053') and host in ('kab205.test','www.kab205.test','admin.kab205.test','disk.kab205.test')

def data(env,limit=12000):
    n=int(env.get('CONTENT_LENGTH','0'))
    if not 0<n<=limit:raise ValueError('Некорректный размер запроса.')
    result=json.loads(env['wsgi.input'].read(n))
    if not isinstance(result,dict):raise ValueError('Некорректный запрос.')
    return result

def reply(start,value,status='200 OK'):
    return p.response(start,json.dumps(value,ensure_ascii=False),status,content_type='application/json')

def me(who):
    kind,subject=who
    if kind=='staff':
        row=owner_accounts.profile(subject)
        name=row['name'] if row and row['name'] else m.ADMIN_PROFILES.get(subject,(subject,''))[0]
        return {'kind':kind,'name':name,'login':subject,'avatar':'college','profile':'/profile'}
    with p.database() as db:
        row=db.execute('SELECT r.name,r.group_code,coalesce(v.updated,0) updated FROM accounts a JOIN roster r ON r.id=a.roster_id LEFT JOIN quiz_characters v ON v.account=a.id WHERE a.id=?',(subject,)).fetchone()
    return {'kind':kind,'name':row['name'],'group':row['group_code']+' · '+academic.badge(row['group_code']).split(' · ')[-1],'avatar':'/account-ui/avatar/'+subject+'?v='+str(row['updated']),'profile':'/profile'}

def resources():
    memory={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key,value=line.split(':',1)
        memory[key]=int(value.strip().split()[0])
    total=memory['MemTotal'];used=total-memory.get('MemAvailable',memory['MemFree'])
    disk=shutil.disk_usage(p.ROOT)
    uptime=float(Path('/proc/uptime').read_text().split()[0])
    def cpu():
        return list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    before=cpu();time.sleep(.12);after=cpu()
    delta=[b-a for a,b in zip(before,after)]
    busy=100*(sum(delta)-delta[3]-delta[4])/max(sum(delta),1)
    return (f'Состояние сервера\nCPU: {busy:.1f}% · {os.cpu_count()} потоков\n'
            f'Нагрузка за 1 / 5 / 15 минут: '+ ' / '.join(f'{v:.2f}' for v in os.getloadavg())+
            f'\nRAM: {used/1048576:.1f} из {total/1048576:.1f} ГБ ({used*100/total:.0f}%)'
            f'\nДиск: {disk.used/2**30:.1f} из {disk.total/2**30:.1f} ГБ · свободно {disk.free/2**30:.1f} ГБ'
            f'\nВремя работы: {uptime/86400:.1f} суток')

def room_access(room,login):
    if room=='general':return room,None
    if room=='server':return 'server:'+login,None
    if room.startswith('dm:'):
        peer=room[3:]
        row=owner_accounts.profile(peer)
        if row and not row['disabled'] and row['role']!='external' and peer!=login:
            return 'dm:'+'|'.join(sorted((login,peer))),peer
    raise ValueError('Выберите доступный чат.')

def messenger_api(env,start,who):
    if who[0]=='student':
        if env['REQUEST_METHOD'] not in ('GET','POST'):
            return reply(start,{'error':'Метод не поддерживается.'},'405 Method Not Allowed')
        return student_dialogues.api(env,start,who,data(env,20000) if env['REQUEST_METHOD']=='POST' else None)
    if who[0]!='staff':return reply(start,{'error':'Доступ только сотрудникам.'},'403 Forbidden')
    login=who[1]
    params=parse_qs(env.get('QUERY_STRING',''))
    profile=owner_accounts.profile(login)
    if not profile or profile['disabled'] or profile['role']=='external':
        return reply(start,{'error':'Доступ только сотрудникам.'},'403 Forbidden')
    if env['REQUEST_METHOD']=='GET':
        if params.get('inbox')==['1']:
            with p.database() as db:
                db.execute('BEGIN')
                return reply(start,{'inbox':chat_inbox.inbox(db,login)})
        requested=params.get('room',['general'])[0]
        if requested.startswith('sc:'):return student_dialogues.api(env,start,who)
        room,peer=room_access(requested,login)
        with p.database() as db:
            db.execute('BEGIN')
            people=[dict(r) for r in db.execute("SELECT login,name,role FROM staff_accounts WHERE disabled=0 AND role!='external' AND login<>? ORDER BY name",(login,))]
            messages=chat_history.staff_messages(db,login,requested,peer)
            inbox=chat_inbox.inbox(db,login,people)
            from chat_presence import cards
            portraits=cards(db,who,people,inbox,env)
        names={r['login']:r['name'] or r['login'] for r in people}
        names[login]=me(who)['name'];names['__server__']='Сервер';names['__system__']='Система'
        for msg in messages:msg['name']=names.get(msg['sender'],msg['sender'])
        for msg in messages:
            if msg['sender']=='__server__' and '\n__SITE_ACTIONS__' in msg['body']:
                msg['body'],payload=msg['body'].split('\n__SITE_ACTIONS__',1)
                try:msg['actions']=json.loads(payload)
                except ValueError:msg['actions']=[]

        return reply(start,{'login':login,'people':people,'messages':messages,'room':requested,'inbox':inbox,'cards':portraits})
    if env['REQUEST_METHOD']!='POST':
        return reply(start,{'error':'Метод не поддерживается.'},'405 Method Not Allowed')
    d=data(env,20000);requested=d.get('room','general')
    if d.get('action')=='open-student' or isinstance(requested,str) and requested.startswith('sc:'):
        return student_dialogues.api(env,start,who,d)
    if not isinstance(requested,str):raise ValueError('Выберите чат.')
    room,peer=room_access(requested,login)
    if 'action' in d:
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            chat_inbox.change(db,login,room,peer,d)
            inbox=chat_inbox.inbox(db,login)
        return reply(start,{'ok':True,'inbox':inbox})
    if requested!='server':
        try:social.clean(d.get('body'))
        except ValueError:return reply(start,{'error':'Проверьте текст. Оскорбления и внешние ссылки запрещены.'},'400 Bad Request')
    body=d.get('body','');nonce=d.get('nonce','')
    if not isinstance(body,str) or not body.strip() or len(body)>4000:raise ValueError('Введите сообщение до 4000 символов.')
    if not isinstance(nonce,str) or not 8<=len(nonce)<=80:raise ValueError('Обновите страницу.')
    now=int(time.time())
    with p.database() as db:
        db.execute('BEGIN IMMEDIATE')
        # A receipt also makes retries of private messages idempotent.
        if db.execute('SELECT 1 FROM channel_messages WHERE sender=? AND nonce=?',(login,nonce)).fetchone():
            return reply(start,{'ok':True})
        if requested=='server':
            previous=db.execute('SELECT created FROM resource_requests WHERE login=?',(login,)).fetchone()
            if previous and now-previous[0]<1:return reply(start,{'error':'Следующий запрос доступен через секунду.'},'429 Too Many Requests')
            db.execute('INSERT INTO resource_requests VALUES(?,?) ON CONFLICT(login) DO UPDATE SET created=excluded.created',(login,now))
            import server_requests
            result,actions=server_requests.respond(body,login,db=db)
            if actions:result+='\n__SITE_ACTIONS__'+json.dumps(actions,ensure_ascii=False)
            db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',(room,login,body.strip(),now,nonce))
            db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',(room,'__server__',result,now,secrets.token_urlsafe(16)))
        elif peer:
            db.execute('INSERT INTO staff_messages(sender,recipient,body,created) VALUES(?,?,?,?)',(login,peer,body.strip(),now))
            db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',('receipt:'+room,login,'',now,nonce))
        else:
            db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',(room,login,body.strip(),now,nonce))
    return reply(start,{'ok':True})

def avatar_upload(env,start,who):
    if who[0]!='student':return reply(start,{'error':'Для сотрудников используется эмблема колледжа.'},'403 Forbidden')
    n=int(env.get('CONTENT_LENGTH','0'))
    if not 0<n<=MAX_AVATAR:return reply(start,{'error':'Максимальный размер — 5 МБ.'},'413 Payload Too Large')
    raw=env['wsgi.input'].read(n)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in ('JPEG','PNG','WEBP') or getattr(source,'n_frames',1)!=1:raise ValueError()
                if source.width*source.height>20_000_000 or min(source.size)<32:raise ValueError()
                source.load()
                picture=ImageOps.fit(ImageOps.exif_transpose(source).convert('RGB'),(256,256),method=Image.Resampling.LANCZOS,centering=(.5,.5))
                out=io.BytesIO();picture.save(out,format='WEBP',quality=85)
    except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombError,Image.DecompressionBombWarning):
        return reply(start,{'error':'Выберите статичное JPG, PNG или WebP до 20 мегапикселей.'},'400 Bad Request')
    with p.database() as db:
        db.execute('INSERT INTO profile_avatars VALUES(?,?,?) ON CONFLICT(account) DO UPDATE SET image=excluded.image,updated=excluded.updated',(who[1],out.getvalue(),time.time_ns()))
    return reply(start,{'ok':True,'avatar':me(who)['avatar']})

def route(env,start):
    import public_feedback
    public=public_feedback.route(env,start)
    if public is not None:return public
    import site_navigation
    transferred=site_navigation.route(env,start)
    if transferred is not None:return transferred
    path=env.get('PATH_INFO','')
    on_disk=env.get('HTTP_HOST')=='disk.kab205.test'
    if not(path.startswith('/account-ui/') or path.startswith('/messenger') or path=='/profile' or on_disk and path.startswith('/communications')):return None
    who=identity(env)
    if path=='/profile':
        if who and who[0]=='staff':return p.redirect(start,'/account-ui/profile')
        return p.redirect(start,p.ORIGIN+'/profile') if on_disk else None
    if not who:return p.redirect(start,p.ORIGIN+'/login') if path=='/messenger' else reply(start,{'error':'Требуется вход.'},'403 Forbidden')
    if env['REQUEST_METHOD'] not in ('GET','POST','HEAD'):return reply(start,{'error':'Метод не поддерживается.'},'405 Method Not Allowed')
    if env['REQUEST_METHOD']=='POST' and not allowed_origin(env):return reply(start,{'error':'Откройте страницу заново.'},'403 Forbidden')
    if path=='/account-ui/staff-style' and env['REQUEST_METHOD']=='POST':
        import staff_style
        return staff_style.api(env,start,who)
    if path=='/account-ui/campus' and env['REQUEST_METHOD']=='POST':
        import campus
        return campus.api(env,start,who)
    if path.startswith('/account-ui/avatar') and env['REQUEST_METHOD']=='POST':return reply(start,{},'410 Gone')
    if path=='/account-ui/attendance-pulse':
        import attendance
        return attendance.pulse(env,start,who)
    import appearance
    seasonal=appearance.route(env,start,who)
    if seasonal is not None:return seasonal
    import profile_extras
    extra=profile_extras.route(env,start,who)
    if extra is not None:return extra
    if on_disk and path.startswith('/communications'):
        import communications
        if who[0]=='staff':return communications.route(env,start,{'login':who[1]})
        with p.database() as db:
            if path=='/communications/info' and env['REQUEST_METHOD']=='GET':
                rows=[dict(r) for r in db.execute('SELECT id,sender_name,sender_role,title,body,created,seen FROM student_notices WHERE account=? ORDER BY id DESC LIMIT 50',(who[1],))]
                return reply(start,{'staff':False,'notices':rows,'count':sum(not r['seen'] for r in rows)})
            if path=='/communications/clear' and env['REQUEST_METHOD']=='POST':
                try:ok=social.clear_notices(db,who[1],data(env))
                except ValueError:ok=False
                return reply(start,{'ok':ok},'200 OK' if ok else '400 Bad Request')
            if path=='/communications/read' and env['REQUEST_METHOD']=='POST':
                try:d=data(env)
                except (ValueError,TypeError):return reply(start,{'error':'Проверьте запрос.'},'400 Bad Request')
                db.execute('UPDATE student_notices SET seen=? WHERE id=? AND account=?',(int(time.time()),d.get('id'),who[1]))
                return reply(start,{'ok':True})
        return reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
    if path=='/account-ui/notifications-preview' and env['REQUEST_METHOD']=='GET':
        if who[0]!='staff':return reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
        import backup_notices
        with p.database() as db:
            items=[{'title':'Заявка на смену пароля','detail':r['name']+' · '+r['group_code']} for r in db.execute("SELECT r.name,r.group_code FROM password_requests q JOIN accounts a ON a.id=q.account JOIN roster r ON r.id=a.roster_id WHERE q.status='pending' AND q.expires>? ORDER BY q.created DESC LIMIT 4",(time.time(),))]
            count=db.execute("SELECT count(*) FROM password_requests WHERE status='pending' AND expires>?",(time.time(),)).fetchone()[0]
        backups=backup_notices.count({'login':who[1]})
        if backups:items.append({'title':'Новые резервные копии','detail':'Непросмотренных событий: '+str(backups)})
        return reply(start,{'count':count+backups,'items':items})
    if path=='/account-ui/me' and env['REQUEST_METHOD']=='GET':return reply(start,me(who))
    if path.startswith('/account-ui/avatar/') and env['REQUEST_METHOD'] in ('GET','HEAD'):
        account=path.removeprefix('/account-ui/avatar/')
        if not account.isdecimal() or len(account)>18:return p.response(start,'','404 Not Found')
        with p.database() as db:
            row=None
            if not row:
                import quiz_cast
                look=quiz_cast.current(db,int(account))
        if row:
            return p.response(start,row[0] if env['REQUEST_METHOD']=='GET' else b'',content_type='image/webp')
        dark=parse_qs(env.get('QUERY_STRING','')).get('theme',['dark'])[0]=='dark'
        return p.response(start,quiz_cast.portrait(look,dark) if env['REQUEST_METHOD']=='GET' else b'',content_type='image/svg+xml')
    if path=='/account-ui/avatar' and env['REQUEST_METHOD']=='POST':
        try:return avatar_upload(env,start,who)
        except (ValueError,TypeError):return reply(start,{'error':'Некорректный запрос.'},'400 Bad Request')
    if path=='/account-ui/avatar/delete' and env['REQUEST_METHOD']=='POST':
        if who[0]!='student':return reply(start,{'error':'Недоступно.'},'403 Forbidden')
        with p.database() as db:db.execute('DELETE FROM profile_avatars WHERE account=?',(who[1],))
        return reply(start,{'ok':True,'avatar':me(who)['avatar']})
    if path=='/messenger/social':return social.route(env,start,who)
    if path.startswith('/messenger/gif/'):return social.gif(path,start)
    if path=='/messenger/contacts':return student_dialogues.contacts(env,start,who)
    if path=='/messenger':
        page=(p.ROOT/'messenger.html').read_text().replace('/*SOCIAL*/',(p.ROOT/'social.js').read_text()).replace('__GIF_COUNT__',str(len(social.gifs()))).replace('__CHAT_KIND__',who[0])
        if who[0]=='staff':
            page=page.replace('<!--STUDENT_PICKER-->',(p.ROOT/'student-picker.html').read_text())
            page+=(p.ROOT/'command-menu.html').read_text()
        return p.response(start,p.page('Мессенджер',page))
    import quick_commands
    command=quick_commands.route(env,start,who)
    if command is not None:return command
    if path=='/messenger/api':
        try:return messenger_api(env,start,who)
        except chat_history.Changed:return reply(start,{'error':'В чате появились новые сообщения. Проверьте их и повторите действие.'},'409 Conflict')
        except (ValueError,TypeError,KeyError):return reply(start,{'error':'Проверьте запрос.'},'400 Bad Request')
    if path=='/account-ui/profile':
        if who[0]!='staff':return p.redirect(start,p.ORIGIN+'/profile')
        import staff_style
        return p.response(start,p.page('Личный кабинет',staff_style.editor(me(who))))
    return reply(start,{'error':'Не найдено.'},'404 Not Found')

def avatar_html(info,css='account-avatar'):
    if info['kind']=='staff':
        import staff_style
        return '<span class="'+css+' staff-avatar" style="padding:0;border-radius:50%;overflow:hidden">'+staff_style.figure(staff_style.get(info['login']),True)+'</span>'
    url=html.escape(info['avatar'],quote=True)
    return '<span class="'+css+' student-avatar"><img class="avatar-light" src="'+url+'&amp;theme=light" alt="Аватар"><img class="avatar-dark" src="'+url+'&amp;theme=dark" alt="Аватар"></span>'

def decorate(body):
    env=REQUEST.get()
    if not env:return body
    who=identity(env)
    if not who:return body
    import site_navigation,re
    header=site_navigation.header(who,env)
    if env.get('PATH_INFO')=='/modules':
        import prompt_lobby
        body=prompt_lobby.catalog(body,who)
    if env.get('PATH_INFO') not in ('/disk/connect','/account-ui/return','/account-ui/accept'):
        pattern=r'<header\b[^>]*class=["\'][^"\']*(?:admin-header|\btop\b)[^"\']*["\'][^>]*>.*?</header>'
        if re.search(pattern,body,re.S):body=re.sub(pattern,lambda match:header,body,count=1,flags=re.S)
        else:body=header+body
    avatar=avatar_html(me(who))
    if who[0]=='student':
        import attendance
        body+=attendance.student_script(env,who[1])
        if env.get('PATH_INFO')=='/profile':
            import profile_extras
            import campus
            block=campus.editor(avatar,who[1])
            body=body.replace('<form method="post">',block+'<form method="post">',1)
    import re
    body=re.sub(r'<a href="(/admin/[^"]+)">',r'<a class="summary-button" href="\1">',body)
    if env.get('PATH_INFO') not in ('/disk/connect','/account-ui/return','/account-ui/accept'):
        body+=(p.ROOT/'chat-inbox.html').read_text()
    return body+(p.ROOT/'campus.html').read_text()+(p.ROOT/'notification-hover.html').read_text()+(p.ROOT/'interface-polish.html').read_text()+(p.ROOT/'community-ui.html').read_text()+(p.ROOT/'student-faces.html').read_text()+(p.ROOT/'navigation-ui.html').read_text()+(p.ROOT/'avatar-extras.html').read_text()+(p.ROOT/'avatar-menu-layout.html').read_text()

def wrap(env,start,core):
    token=REQUEST.set(env)
    try:
        routed=route(env,start)
        return routed if routed is not None else core(env,start)
    finally:REQUEST.reset(token)
