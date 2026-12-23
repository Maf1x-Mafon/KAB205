import transition_page
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import time
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote
import portal as p
import management as m
import owner_accounts
import threading

ROOT=p.ROOT/'private/library'
HOST='disk.kab205.test'
ORIGIN='https://'+HOST+':2053'
COOKIE='__Host-kab205-disk'
KEY=p.ROOT/'private/disk.key'
SYNC_LOCK=threading.Lock()
SEEN={}

def sync_media():
    import module_media,shutil
    with SYNC_LOCK:
        with p.database() as db:
            courses=[('python','Базовый Python')]+[(r['id'],r['title']) for r in db.execute('SELECT id,title FROM extra_courses')]
        for ident,title in courses:
            source=p.MODULE_PATH if ident=='python' else p.ROOT/'private/courses'/(ident+'.html')
            if not source.is_file():continue
            fingerprint=(source.stat().st_mtime_ns,source.stat().st_size,title)
            if SEEN.get(ident)==fingerprint:continue
            folder=ROOT/ident
            folder.mkdir(mode=0o700,parents=True,exist_ok=True)
            (folder/'Название модуля.txt').write_text(title)
            _,names=module_media.prepared(source)
            for name in names:
                target=folder/name
                if not target.exists():shutil.copy2(p.ROOT/'private/module-media'/name,target)
            SEEN[ident]=fingerprint

def setup():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not KEY.exists():
        fd=os.open(KEY,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
    with p.database() as db:
        db.executescript('CREATE TABLE IF NOT EXISTS disk_sessions(token TEXT PRIMARY KEY,kind TEXT,subject TEXT,expires INTEGER); CREATE TABLE IF NOT EXISTS disk_tickets(token TEXT PRIMARY KEY,kind TEXT,subject TEXT,expires INTEGER,agent TEXT);')

def principal(env):
    a=m.identity(env)
    if a:
        staff=owner_accounts.profile(a['login'])
        return ('staff',a['login']) if not staff or staff['role']!='external' else None
    student=m.student(env)
    return ('student',str(student[0])) if student else None

def valid(kind,subject):
    with p.database() as db:
        if kind=='staff':
            a=db.execute('SELECT login FROM administrators WHERE login=? AND verifier IS NOT NULL',(subject,)).fetchone()
            staff=owner_accounts.profile(subject,db)
            return bool(a and (not staff or not staff['disabled'] and staff['role']!='external') and db.execute('SELECT 1 FROM admin_sessions WHERE login=? AND expires>?',(subject,time.time())).fetchone())
        return bool(db.execute('SELECT id FROM accounts WHERE id=? AND NOT EXISTS(SELECT 1 FROM student_access WHERE roster=accounts.roster_id AND blocked=1)',(subject,)).fetchone() and db.execute('SELECT 1 FROM sessions WHERE account_id=? AND expires>?',(subject,time.time())).fetchone())

def media_ticket(env,course):
    who=principal(env)
    if not who:return ''
    payload=json.dumps([*who,course,int(time.time())+43200],separators=(',',':'))
    import base64
    data=base64.urlsafe_b64encode(payload.encode()).decode().rstrip('=')
    return data+'.'+hmac.new(KEY.read_bytes(),data.encode(),hashlib.sha256).hexdigest()

def video_allowed(env,course):
    import base64,courses
    try:
        data,sig=parse_qs(env.get('QUERY_STRING','')).get('ticket',[''])[0].split('.')
        if not hmac.compare_digest(sig,hmac.new(KEY.read_bytes(),data.encode(),hashlib.sha256).hexdigest()):return False
        kind,subject,bound,expires=json.loads(base64.urlsafe_b64decode(data+'='*(-len(data)%4)))
        if bound!=course or expires<time.time() or not valid(kind,subject):return False
        if kind=='student':
            with p.database() as db:
                row=db.execute('SELECT visible FROM extra_courses WHERE id=?',(course,)).fetchone()
            return bool(row and row[0] and not courses.prerequisite(int(subject),course))
        return True
    except (ValueError,TypeError):return False

def stream(env,start,path):
    size=path.stat().st_size
    begin,end=0,size-1
    status='200 OK'
    range_header=env.get('HTTP_RANGE','')
    if len(range_header)>128:
        start('416 Range Not Satisfiable',[('Content-Range',f'bytes */{size}')]);return []
    if range_header:
        match=re.fullmatch(r'bytes=(\d*)-(\d*)',range_header)
        if not match or not any(match.groups()):
            start('416 Range Not Satisfiable',[('Content-Range',f'bytes */{size}')]);return []
        a,b=match.groups()
        if a:begin=int(a);end=min(int(b) if b else end,end)
        else:begin=max(0,size-int(b))
        if begin>end or begin>=size:
            start('416 Range Not Satisfiable',[('Content-Range',f'bytes */{size}')]);return []
        status='206 Partial Content'
    headers=[('Content-Type',mimetypes.guess_type(path.name)[0] or 'application/octet-stream'),('Content-Length',str(end-begin+1)),('Accept-Ranges','bytes'),('Cache-Control','private, no-store'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; sandbox"),('Referrer-Policy','no-referrer'),('Cross-Origin-Resource-Policy','cross-origin')]
    if env.get('QUERY_STRING')=='download=1' or path.suffix.lower() not in ('.mp4','.webm','.png','.jpg','.jpeg','.gif','.pdf'):
        headers.append(('Content-Disposition',"attachment; filename*=UTF-8''"+quote(path.name)))
    if status.startswith('206'):headers.append(('Content-Range',f'bytes {begin}-{end}/{size}'))
    start(status,headers)
    if env['REQUEST_METHOD']=='HEAD':return []
    def chunks():
        with path.open('rb') as f:
            f.seek(begin);remaining=end-begin+1
            while remaining:
                data=f.read(min(262144,remaining))
                if not data:break
                remaining-=len(data)
                yield data
    return chunks()

def route(env,start):
    path=env.get('PATH_INFO','/')
    method=env['REQUEST_METHOD']
    if path.startswith('/lesson-video/'):
        parts=path.removeprefix('/lesson-video/').split('/',1)
        if len(parts)!=2:return p.response(start,'','404 Not Found')
        course,name=parts
        name=unquote(name)
        if '/' in name or chr(92) in name or chr(0) in name or name.startswith('.'):return p.response(start,'','403 Forbidden')
        if not re.fullmatch('[a-f0-9]{16}',course) or '/' in name or not video_allowed(env,course):return p.response(start,'Доступ запрещён','403 Forbidden')
        f=ROOT/course/name
        return stream(env,start,f) if f.is_file() and method in ('GET','HEAD') else p.response(start,'Не найдено','404 Not Found')
    if path=='/disk/connect' and env.get('HTTP_HOST') in ('kab205.test','admin.kab205.test','www.kab205.test'):
        who=principal(env)
        if not who:return p.redirect(start,p.ORIGIN+'/login')
        ticket=secrets.token_urlsafe(32)
        with p.database() as db:
            db.execute('DELETE FROM disk_tickets WHERE expires<?',(time.time(),))
            db.execute('INSERT INTO disk_tickets VALUES(?,?,?,?,?)',(p.digest(ticket),*who,int(time.time())+60,p.digest(env.get('HTTP_USER_AGENT',''))))
        body=f'<form id="disk-transfer" method="post" action="{ORIGIN}/session"><input type="hidden" name="ticket" value="{ticket}"><button>Открыть материалы</button></form><script>document.getElementById("disk-transfer").submit()</script>'
        return p.response(start,transition_page.page(body,'Материалы'),headers=[('Referrer-Policy','strict-origin-when-cross-origin'),('Content-Security-Policy',f"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action {ORIGIN}; base-uri 'none'")])
    if env.get('HTTP_HOST')!=HOST:return None
    if path in ('/portal.css','/college.png','/college-dark.svg') and method in ('GET','HEAD'):
        file=p.ROOT/path[1:]
        return p.response(start,file.read_bytes() if method=='GET' else b'',content_type={'/portal.css':'text/css; charset=utf-8','/college.png':'image/png','/college-dark.svg':'image/svg+xml'}[path])

    if path=='/session' and method=='POST':
        if not (env.get('HTTP_ORIGIN') in ('https://kab205.test','https://kab205.test:2053','https://admin.kab205.test','https://admin.kab205.test:2053','https://www.kab205.test','https://www.kab205.test:2053') or env.get('HTTP_ORIGIN') in ('','null') and env.get('HTTP_SEC_FETCH_SITE') in ('same-site','same-origin')):return p.response(start,'','403 Forbidden')
        n=int(env.get('CONTENT_LENGTH','0'))
        if not 0<n<512:return p.response(start,'','400 Bad Request')
        ticket=parse_qs(env['wsgi.input'].read(n).decode()).get('ticket',[''])[0]
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM disk_tickets WHERE token=? AND expires>?',(p.digest(ticket),time.time())).fetchone()
            if not row or row['agent']!=p.digest(env.get('HTTP_USER_AGENT','')) or not valid(row['kind'],row['subject']):return p.response(start,'Повторите вход','403 Forbidden')
            db.execute('DELETE FROM disk_tickets WHERE token=?',(p.digest(ticket),))
            token=secrets.token_urlsafe(32)
            db.execute('INSERT INTO disk_sessions VALUES(?,?,?,?)',(p.digest(token),row['kind'],row['subject'],int(time.time())+28800))
        return p.redirect(start,'/',f'{COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=28800')
    cookie=SimpleCookie()
    try:cookie.load(env.get('HTTP_COOKIE',''))
    except Exception:pass
    token=cookie[COOKIE].value if COOKIE in cookie else ''
    with p.database() as db:session=db.execute('SELECT * FROM disk_sessions WHERE token=? AND expires>?',(p.digest(token),time.time())).fetchone()
    if not session or not valid(session['kind'],session['subject']):
        import status_pages
        return p.response(start, status_pages.BAD_REQUEST + '</body></html>', '400 Bad Request')
    folder=parse_qs(env.get('QUERY_STRING','')).get('folder',[''])[0]
    import disk_explorer
    try:target=disk_explorer.safe_path(folder)
    except (ValueError,OSError):return p.response(start,'','403 Forbidden')
    hidden=disk_explorer.hidden_roots(session)
    if session['kind']=='student':
        import academic
        with p.database() as db:
            mine=academic.account_modules(db,int(session['subject']))
            hidden=set(hidden)|({'python'}|{row[0] for row in db.execute('SELECT id FROM extra_courses')})-mine
    def unavailable(item):
        parts=item.relative_to(ROOT.resolve()).parts
        return bool(parts and parts[0] in hidden)
    if unavailable(target):return p.response(start,'','404 Not Found')
    if path.startswith('/file/'):
        try:f=disk_explorer.safe_path(path[6:].encode('latin1').decode('utf8'))
        except (ValueError,OSError):return p.response(start,'','403 Forbidden')
        if unavailable(f):return p.response(start,'','404 Not Found')
        if f.name=='Название модуля.txt':return p.response(start,'','403 Forbidden')
        if not f.is_relative_to(ROOT.resolve()) or not f.is_file():return p.response(start,'','404 Not Found')
        return stream(env,start,f) if method in ('GET','HEAD') else p.response(start,'','405 Method Not Allowed')
    import disk_explorer
    mutated=disk_explorer.mutate(env,start,session,target)
    if mutated is not None:return mutated
    if method=='POST':
        if session['kind']!='staff' or not __import__('community').allowed_origin(env):return p.response(start,'','403 Forbidden')
        if path=='/upload' and target.is_dir():
            name=Path(unquote(env.get('HTTP_X_FILENAME',''))).name
            n=int(env.get('CONTENT_LENGTH','0'))
            if not name or name=='Название модуля.txt' or name.startswith('.') or len(name)>240 or any(ord(c)<32 for c in name) or '/' in name or chr(92) in name or not 0<n<=1073741824:return p.response(start,'','400 Bad Request')
            tmp=target/('.upload-'+secrets.token_hex(8))
            try:
                with tmp.open('xb') as f:
                    remain=n
                    while remain:
                        chunk=env['wsgi.input'].read(min(262144,remain))
                        if not chunk:raise ValueError()
                        f.write(chunk);remain-=len(chunk)
                if (target/name).exists():return p.response(start,'Файл уже существует','409 Conflict')
                os.link(tmp,target/name)
            finally:tmp.unlink(missing_ok=True)
            return p.response(start,'Загружено')
        if path=='/delete':
            n=int(env.get('CONTENT_LENGTH','0'))
            if not 0<n<4096:return p.response(start,'','400 Bad Request')
            rel=parse_qs(env['wsgi.input'].read(n).decode()).get('file',[''])[0]
            try:f=disk_explorer.safe_path(rel)
            except (ValueError,OSError):return p.response(start,'','403 Forbidden')
            if disk_explorer.protected(f):return p.response(start,'Файл защищён','403 Forbidden')
            if not f.is_relative_to(ROOT.resolve()) or not f.is_file():return p.response(start,'','400 Bad Request')
            f.unlink()
            return p.redirect(start,'/?folder='+quote(folder))
        return p.response(start,'','405 Method Not Allowed')
    if not target.is_dir():return p.response(start,'','404 Not Found')
    sync_media()
    return disk_explorer.page(env,start,session,folder,target,hidden=hidden)
