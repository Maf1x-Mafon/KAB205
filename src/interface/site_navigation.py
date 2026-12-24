import transition_page
import ui_art
"""Shared header and one-use return from the disk to the account's own host."""
import html
import json
import secrets
import time
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlencode
import portal as p
import disk_portal
import admin_domain

def setup():
    with p.database() as db:
        import arcade
        arcade.setup(db)
        db.execute('CREATE TABLE IF NOT EXISTS site_returns(ticket TEXT PRIMARY KEY,kind TEXT,subject TEXT,destination TEXT,expires INTEGER,session_expires INTEGER,agent TEXT)')

def destination(who,key):
    staff=who[0]=='staff'
    base=admin_domain.ADMIN if staff else p.ORIGIN
    paths={'arcade':'/account-ui/arcade','modules':'/modules','profile':'/account-ui/profile' if staff else '/profile','progress':'/my-progress','messenger':'/messenger','admin':'/admin','backups':'/admin/backups','requests':'/admin/password-requests','logout':'/logout'}
    if key not in paths or not staff and key in ('admin','backups','requests'):raise ValueError()
    return base,paths[key]

def header(who,env):
    import community
    info=community.me(who);staff=who[0]=='staff';on_disk=env.get('HTTP_HOST')=='disk.kab205.test'
    path=env.get('PATH_INFO','/')
    active='materials' if on_disk and not path.startswith('/messenger') else 'messenger' if path.startswith('/messenger') else 'backups' if path.startswith('/admin/backups') else 'admin' if path.startswith('/admin') or path=='/account-ui/appearance' else 'profile' if path in ('/profile','/account-ui/profile') else 'progress' if path.startswith('/my-progress') else 'modules'
    entries=[('modules','Модули'),('materials','Материалы')]
    if staff:
        entries=[('messenger','Мессенджер')]+entries+[('admin','Управление')]
        if who[1]=='portalowner':entries.append(('backups','Резервные копии'))
    else:entries.extend([('messenger','Мессенджер'),('progress','Мой прогресс'),('profile','Личный кабинет')])
    if not staff:
        entries.append(('arcade','Мини-игры'))
        if path=='/account-ui/arcade':active='arcade'
    def link(key):
        if key=='materials':return '/' if on_disk else '/disk/connect'
        if on_disk:return '/account-ui/return?'+urlencode({'destination':key})
        return destination(who,key)[1]
    nav=''
    for key,label in entries:
        current=' aria-current="page"' if key==active else ''
        nav+='<a class="nav-button" data-page="'+key+'" href="'+html.escape(link(key),quote=True)+'"'+current+'>'+ui_art.icon(key)+'<span>'+label+'</span></a>'
    role=info.get('group','')
    if staff:
        import management
        role=management.administrator_profile({'login':who[1]})[1]
    logout_action='/account-ui/disk-logout' if on_disk else '/admin/logout' if staff else '/logout'
    alerts=''
    if staff:
        import password_recovery,backup_notices
        count=password_recovery.count()+backup_notices.count({'login':who[1]})
        svg='<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></svg>'
        alerts='<a class="recovery-alert" href="'+link('requests')+'" aria-label="Заявки и уведомления: '+str(count)+'">'+svg+'<span class="notification-count">'+str(count)+'</span></a>'
    name=html.escape(info['name'])
    return ('<header class="admin-header unified-header" data-active="'+active+'"><a class="admin-brand" href="'+link('modules')+'"><img src="/college.png" alt="Колледж Царицыно"><span>'+('Портал преподавателя' if staff else 'Учебный кабинет')+'</span></a><nav class="tabs admin-tabs" aria-label="Основная навигация">'+nav+'</nav><div class="header-notifications">'+alerts+'</div><div class="admin-account"><a class="avatar-profile-link" href="'+link('profile')+'" aria-label="Личный кабинет">'+community.avatar_html(info)+'</a><div class="admin-identity"><strong title="'+html.escape(info['name'],quote=True)+'">'+name+'</strong><span>'+html.escape(role)+'</span></div><form action="'+logout_action+'" method="post"><button class="logout">Выйти</button></form></div></header>')

def route(env,start):
    path=env.get('PATH_INFO','');host=env.get('HTTP_HOST','').split(':')[0]
    if path=='/account-ui/arcade/result':
        import arcade,management
        return arcade.route(env,start,management.student(env) if not management.identity(env) and host in ('kab205.test','www.kab205.test') else None)
    if path=='/account-ui/arcade':
        import management
        student=management.student(env)
        if not student or management.identity(env) or host not in ('kab205.test','www.kab205.test'):
            return p.response(start,'Доступ только для студентов','403 Forbidden')
        if env['REQUEST_METHOD'] not in ('GET','HEAD'):
            return p.response(start,'','405 Method Not Allowed')
        body=(p.ROOT/'arcade.html').read_text().replace('__UID__',str(int(student[0])))
        return p.response(start,p.page('Мини-игры',body),headers=[('Cache-Control','private, no-store')])
    if path not in ('/account-ui/return','/account-ui/accept','/account-ui/disk-logout'):return None
    import community
    if path=='/account-ui/accept':
        origin=env.get('HTTP_ORIGIN','')
        allowed=origin in ('https://disk.kab205.test','https://disk.kab205.test:2053') or origin in ('','null') and env.get('HTTP_SEC_FETCH_SITE') in ('same-site','same-origin')
        if env['REQUEST_METHOD']!='POST' or not allowed:return p.response(start,'','403 Forbidden')
        try:
            size=int(env.get('CONTENT_LENGTH','0'))
            if not 0<size<512:raise ValueError()
            ticket=parse_qs(env['wsgi.input'].read(size).decode()).get('ticket',[''])[0]
            with p.database() as db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT * FROM site_returns WHERE ticket=? AND expires>?',(p.digest(ticket),time.time())).fetchone()
                if not row or row['agent']!=p.digest(env.get('HTTP_USER_AGENT','')) or not disk_portal.valid(row['kind'],row['subject']):raise ValueError()
                who=(row['kind'],row['subject']);base,target=destination(who,row['destination'])
                if host!=base.removeprefix('https://').split(':')[0]:raise ValueError()
                db.execute('DELETE FROM site_returns WHERE ticket=?',(p.digest(ticket),))
                token=secrets.token_urlsafe(32);expires=min(row['session_expires'],int(time.time())+28800)
                if expires<=time.time():raise ValueError()
                if who[0]=='staff':
                    db.execute('INSERT INTO admin_sessions VALUES(?,?,?)',(p.digest(token),who[1],expires))
                    cookie=f'__Host-kab205-admin={token}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={expires-int(time.time())}'
                else:
                    db.execute('INSERT INTO sessions VALUES(?,?,?)',(p.digest(token),who[1],expires))
                    cookie=p.set_cookie(token,expires-int(time.time()))
            if row['destination']=='logout':
                action='/admin/logout' if who[0]=='staff' else '/logout'
                body='<form id="finish-logout" method="post" action="'+action+'"><button>Выйти</button></form><script>document.getElementById("finish-logout").submit()</script>'
                return p.response(start,transition_page.page(body,'Вход в кабинет'),headers=[('Set-Cookie',cookie)])
            return p.redirect(start,target,cookie)
        except (ValueError,TypeError,UnicodeError):return p.redirect(start,p.ORIGIN+'/login')
    who=community.identity(env)
    if not who:return p.redirect(start,p.ORIGIN+'/login')
    if path=='/account-ui/disk-logout':
        if env['REQUEST_METHOD']!='POST' or not community.allowed_origin(env):return p.response(start,'','403 Forbidden')
        key='logout'
    else:
        key=parse_qs(env.get('QUERY_STRING','')).get('destination',['modules'])[0]
    try:base,target=destination(who,key)
    except ValueError:return p.response(start,'','400 Bad Request')
    if host!='disk.kab205.test':return p.redirect(start,base+target)
    cookies=SimpleCookie();cookies.load(env.get('HTTP_COOKIE',''))
    value=cookies.get(disk_portal.COOKIE)
    if not value:return p.redirect(start,p.ORIGIN+'/login')
    disk_token=value.value
    ticket=secrets.token_urlsafe(32)
    with p.database() as db:
        session=db.execute('SELECT expires FROM disk_sessions WHERE token=? AND expires>?',(p.digest(disk_token),time.time())).fetchone()
        if not session:return p.redirect(start,p.ORIGIN+'/login')
        db.execute('DELETE FROM site_returns WHERE expires<=?',(time.time(),))
        db.execute('INSERT INTO site_returns VALUES(?,?,?,?,?,?,?)',(p.digest(ticket),*who,key,int(time.time())+60,session['expires'],p.digest(env.get('HTTP_USER_AGENT',''))))
        if key=='logout':db.execute('DELETE FROM disk_sessions WHERE token=?',(p.digest(disk_token),))
    destination_label={'arcade':'Мини-игры','modules':'Учебные модули','profile':'Личный кабинет','progress':'Мой прогресс','messenger':'Мессенджер','admin':'Управление','backups':'Резервные копии','requests':'Уведомления','logout':'Вход в кабинет'}[key]
    body='<main class="form-area"><div><h1>Открываем кабинет</h1><form id="site-return" action="'+base+'/account-ui/accept" method="post"><input type="hidden" name="ticket" value="'+ticket+'"><button>Продолжить</button></form></div></main><script>document.getElementById("site-return").submit()</script>'
    return p.response(start,transition_page.page(body,destination_label),headers=[('Referrer-Policy','strict-origin-when-cross-origin'),('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action "+base+"; base-uri 'none'")])
