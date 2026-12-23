"""Local request controls, student challenge and server-side pace alerts."""
import hashlib,io,json,re,secrets,time,threading,os
from pathlib import Path
from urllib.parse import parse_qs
import portal as p

LOCK=threading.Lock()
BUCKETS={}

def setup():
    with p.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS login_challenges(token TEXT PRIMARY KEY,answer TEXT,source TEXT,expires INTEGER);
        CREATE TABLE IF NOT EXISTS lesson_visits(account INTEGER REFERENCES accounts(id) ON DELETE CASCADE,course TEXT,lesson INTEGER,started INTEGER,PRIMARY KEY(account,course,lesson));
        CREATE TABLE IF NOT EXISTS pace_baseline(account INTEGER REFERENCES accounts(id) ON DELETE CASCADE,course TEXT,completed INTEGER,started INTEGER,PRIMARY KEY(account,course));
        CREATE TABLE IF NOT EXISTS security_alerts(id INTEGER PRIMARY KEY,account INTEGER REFERENCES accounts(id) ON DELETE CASCADE,course TEXT,completed INTEGER,kind TEXT,created INTEGER,UNIQUE(account,course,completed,kind));
        """)

def source(env):
    return p.digest((env.get('HTTP_X_REAL_IP') or env.get('REMOTE_ADDR',''))+'|'+env.get('HTTP_USER_AGENT',''))

def limited(env):
    identity=source(env);now=time.monotonic()
    if env.get("REQUEST_METHOD")=="POST" and re.fullmatch(r"/modules/custom/b2604ac00100000[234]/lab",env.get("PATH_INFO","")) and p.get_cookie(env):
        import management
        student=management.student(env)
        if student:identity=p.digest("lab-account-"+str(student[0]))
    category='login' if env.get('PATH_INFO') in ('/login','/student/login','/register','/admin/login') and env['REQUEST_METHOD']=='POST' else 'write' if env['REQUEST_METHOD']=='POST' else 'read'
    capacity,rate={'login':(20,1/8),'write':(100,5),'read':(300,30)}[category]
    with LOCK:
        if len(BUCKETS)>10000:
            for key,(_,seen) in list(BUCKETS.items()):
                if now-seen>600:BUCKETS.pop(key,None)
            if len(BUCKETS)>12000:return True
        key=(identity,category);tokens,last=BUCKETS.get(key,(capacity,now))
        tokens=min(capacity,tokens+(now-last)*rate)
        BUCKETS[key]=(max(0,tokens-1),now)
        return tokens<1

def challenge(env,start):
    if env['REQUEST_METHOD']!='GET':return p.response(start,'','405 Method Not Allowed')
    token=secrets.token_urlsafe(24);answer=secrets.randbelow(5)+2
    with p.database() as db:
        db.execute('DELETE FROM login_challenges WHERE expires<=?',(time.time(),))
        db.execute('INSERT INTO login_challenges VALUES(?,?,?,?)',(p.digest(token),p.digest(str(answer)),source(env),int(time.time())+600))
    import owner_accounts
    with p.database() as db:staff=[r[0] for r in db.execute('SELECT login FROM administrators')]
    return p.response(start,json.dumps({'token':token,'target':answer,'max':8,'staff':staff+['staffalias']}),content_type='application/json')

def login_check(env):
    if env['REQUEST_METHOD']!='POST' or env.get('PATH_INFO') not in ('/login','/student/login','/register'):return None
    try:
        size=int(env.get('CONTENT_LENGTH','0'))
        if not 0<size<=8192:return ('400 Bad Request','Некорректный запрос.')
        raw=env['wsgi.input'].read(size);env['wsgi.input']=io.BytesIO(raw)
        fields=parse_qs(raw.decode(),max_num_fields=24)
        login=fields.get('email',fields.get('login',['']))[0].strip().casefold()
        import owner_accounts
        if owner_accounts.known('staffmember' if login=='staffalias' else login):return None
        token=fields.get('challenge_token',[''])[0];answer=fields.get('challenge_answer',[''])[0]
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM login_challenges WHERE token=?',(p.digest(token),)).fetchone()
            db.execute('DELETE FROM login_challenges WHERE token=?',(p.digest(token),))
        if not row or row['expires']<time.time() or row['source']!=source(env) or not secrets.compare_digest(row['answer'],p.digest(answer)):
            return ('400 Bad Request','Проверка входа не пройдена. Обновите страницу и выполните проверку.')
    except (ValueError,TypeError,UnicodeError):return ('400 Bad Request','Некорректный запрос.')

def course_for(env):
    path=env.get('PATH_INFO','')
    if path in ('/modules/python','/progress'):return 'python'
    match=re.match(r'/modules/custom/([a-f0-9]{16})(?:/content|/save)?$',path)
    return match[1] if match else None

def pace(env,who,course,before=None):
    import management
    now=int(time.time())
    with p.database() as db:
        if course=='python':
            row=db.execute('SELECT completed FROM progress WHERE account_id=?',(who,)).fetchone();count=row[0] if row else 0;total=management.total()
        else:
            row=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(course,who)).fetchone();count=row[0] if row else 0
            row=db.execute('SELECT lessons FROM extra_courses WHERE id=?',(course,)).fetchone()
            if not row:return None
            total=row[0]
        baseline=db.execute('SELECT * FROM pace_baseline WHERE account=? AND course=?',(who,course)).fetchone()
        if not baseline:
            db.execute('INSERT INTO pace_baseline VALUES(?,?,?,?)',(who,course,count,now))
            db.execute('INSERT OR IGNORE INTO lesson_visits VALUES(?,?,?,?)',(who,course,count,now))
            return count
        if before is None:
            db.execute('INSERT OR IGNORE INTO lesson_visits VALUES(?,?,?,?)',(who,course,count,now))
            return count
        if count<=before:return count
        visit=db.execute('SELECT started FROM lesson_visits WHERE account=? AND course=? AND lesson=?',(who,course,before)).fetchone()
        elapsed=now-visit[0] if visit else None
        kinds=[]
        if elapsed is not None and elapsed<20*(count-before):kinds.append(('lesson',f'{count-before} уроков за {elapsed} сек.'))
        if count>=total and baseline['completed']==0 and now-baseline['started']<total*30:kinds.append(('module',f'Модуль из {total} уроков за {now-baseline["started"]} сек.'))
        student=db.execute('SELECT r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE a.id=?',(who,)).fetchone()
        for kind,detail in kinds:
            added=db.execute('INSERT OR IGNORE INTO security_alerts(account,course,completed,kind,created) VALUES(?,?,?,?,?)',(who,course,count,kind,now)).rowcount
            if added and student:
                body='Проверка темпа обучения: '+student['name']+' · '+student['group_code']+'\n'+detail+'\nЭто сигнал для проверки преподавателем. Прогресс сохранён.'
                for staff in db.execute("SELECT login FROM staff_accounts WHERE disabled=0 AND role!='external'").fetchall():
                    db.execute('INSERT INTO channel_messages(room,sender,body,created,nonce) VALUES(?,?,?,?,?)',('server:'+staff['login'],'__system__',body,now,secrets.token_urlsafe(16)))
        db.execute('INSERT OR IGNORE INTO lesson_visits VALUES(?,?,?,?)',(who,course,count,now))
    return count

def tree(env,start,who):
    import community
    if not who or who!=('staff','portalowner'):return p.response(start,'Доступ запрещён','403 Forbidden')
    folder=parse_qs(env.get('QUERY_STRING','')).get('path',[''])[0]
    root=p.ROOT.resolve();target=(root/folder).resolve()
    if not target.is_relative_to(root) or not target.is_dir():return p.response(start,'','404 Not Found')
    import html
    from urllib.parse import quote
    out='<main class="catalog"><h1>Дерево сайта</h1><p><a href="/">Материалы</a> · <a href="/owner/tree">Корень сайта</a></p><p>'+html.escape('/'+folder)+'</p><ul>'
    if folder:out+='<li><a href="/owner/tree?path='+quote(str(Path(folder).parent).replace('.','',1) if str(Path(folder).parent)=='.' else str(Path(folder).parent))+'">На уровень выше</a></li>'
    for file in sorted(target.iterdir(),key=lambda f:(not f.is_dir(),f.name.casefold())):
        rel=file.relative_to(root).as_posix()
        out+='<li style="padding:6px;overflow-wrap:anywhere">'+('<a href="/owner/tree?path='+quote(rel)+'">'+html.escape(file.name)+'/</a>' if file.is_dir() and not file.is_symlink() else html.escape(file.name))+'</li>'
    return p.response(start,p.page('Дерево сайта',out+'</ul></main>'))

def wrap(env,start,core):
    host=env.get('HTTP_HOST','').split(':')[0]
    if host not in ('kab205.test','www.kab205.test','admin.kab205.test','disk.kab205.test','test.kab205.test','backup.kab205.test'):
        return p.response(start,'','400 Bad Request')
    length=env.get('CONTENT_LENGTH','')
    if length and (not length.isdecimal() or len(length)>12):return p.response(start,'','400 Bad Request')
    from urllib.parse import unquote
    value=unquote(env.get('PATH_INFO','')+'?'+env.get('QUERY_STRING',''))
    if chr(0) in value or len(value)>32768:return p.response(start,'','400 Bad Request')
    if limited(env):return p.response(start,'Слишком много запросов. Повторите позже.','429 Too Many Requests',headers=[('Retry-After','10')])
    path=env.get('PATH_INFO','')
    if host=='backup.kab205.test':
        import backup_domain
        return backup_domain.dispatch(env,start)
    if path=='/security/challenge':return challenge(env,start)
    import community
    if path=='/owner/tree':
        import owner_explorer
        return owner_explorer.route(env,start,community.identity(env))
    failed=login_check(env)
    if failed:return p.response(start,failed[1],failed[0])
    who=None;course=course_for(env);before=None
    if course:
        import management
        user=management.student(env)
        if user and not management.identity(env):
            who=user[0]
            try:before=pace(env,who,course)
            except Exception:
                import logging;logging.exception('Pace baseline unavailable');who=None
    result=[]
    body=core(env,lambda status,headers:result.append((status,headers)))
    status,headers=result[0]
    if who and env['REQUEST_METHOD']=='POST' and status.startswith(('200','303')):
        try:pace(env,who,course,before)
        except Exception:
            import logging;logging.exception('Pace check unavailable')
    start(status,headers)
    return body
