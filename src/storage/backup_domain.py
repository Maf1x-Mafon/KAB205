"""Owner-only bridge for the recovery tab. Never forward the portal cookie."""
import html
import re
import secrets
import time
from http.cookies import SimpleCookie, CookieError
from urllib.parse import parse_qs

import backup_runtime as runtime
import status_pages
import portal as p

HOST = 'backup.kab205.test'
BASE = 'https://' + HOST + ':2053'
ADMIN = 'https://admin.kab205.test:2053'
HOME = 'https://kab205.test:2053'
COOKIE = '__Host-kab205-backup'
OWNER = 'portalowner'
ENTRY = '/admin/backups'
DOWNLOAD = ENTRY + '/download'
ORIGINS = {'https://admin.kab205.test', ADMIN}

def bad(start, direct=False):
    # A direct bookmark can also use a live owner login. Only the admin
    # origin sees its cookie. Anonymous requests still get a genuine 400.
    script = ""
    headers = []
    if direct:
        script = """<script>
        (async()=>{
         try {
          if(document.referrer===location.origin+'/session')return;
          const r=await fetch('""" + ADMIN + ENTRY + """',{method:'POST',credentials:'include',cache:'no-store',redirect:'error'});
          if(!r.ok)return;
          const ticket=await r.text();
          if(!/^[A-Za-z0-9_-]{43}$/.test(ticket))return;
          const f=document.createElement('form'), field=document.createElement('input');
          f.method='post';f.action='/session';field.type='hidden';field.name='ticket';field.value=ticket;
          f.append(field);document.body.append(f);f.submit();
         } catch {}
        })()</script>"""
        headers = [('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'unsafe-inline'; connect-src "+ADMIN+"; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")]
    return p.response(start, status_pages.BAD_REQUEST + script + '</body></html>', '400 Bad Request', headers=headers)

def owner(session):
    import owner_accounts
    if not session:
        return None
    with p.database() as db:
        row = db.execute('SELECT login,expires FROM admin_sessions WHERE token=? AND login=? AND expires>?',
                         (session, OWNER, time.time())).fetchone()
        if row:
            profile = owner_accounts.profile(row['login'], db)
            if not profile or not (profile['disabled'] or profile['role']=='external'):
                return row
    return None

def ensure(db):
    db.execute('''CREATE TABLE IF NOT EXISTS backup_sessions(
        token TEXT PRIMARY KEY, parent TEXT NOT NULL, expires INTEGER NOT NULL,
        agent TEXT NOT NULL, destination TEXT, origin TEXT)''')

def agent(env):
    return p.digest(env.get('HTTP_USER_AGENT',''))

def connect(env, start):
    """Called only through the portal's existing backup routes."""
    host = env.get('HTTP_HOST','').split(':')[0]
    method = env['REQUEST_METHOD']
    path = env['PATH_INFO']
    bookmark = (host=='admin.kab205.test' and method=='POST' and path==ENTRY
                and env.get('HTTP_ORIGIN')==BASE and env.get('CONTENT_LENGTH','') in ('','0'))
    if host!='admin.kab205.test' or path!=ENTRY or (method!='GET' and not bookmark):
        return bad(start)
    try:
        parent = runtime.session_key(env)
    except CookieError:
        return bad(start)
    cors = [('Access-Control-Allow-Origin',BASE),('Access-Control-Allow-Credentials','true'),('Vary','Origin')]
    if not owner(parent):
        if bookmark:
            return p.response(start,b'','204 No Content','text/plain',headers=cors)
        return bad(start)
    dest = '/'
    now = int(time.time())
    ticket = secrets.token_urlsafe(32)
    with runtime.control() as db:
        ensure(db)
        db.execute('DELETE FROM backup_sessions WHERE expires<=?',(now,))
        db.execute('INSERT INTO backup_sessions VALUES(?,?,?,?,?,?)',
                   (p.digest(ticket),parent,now+45,agent(env),dest,HOST if bookmark else host))
    if bookmark:
        return p.response(start,ticket,content_type='text/plain; charset=utf-8',headers=cors)
    form = ('<!doctype html><html lang="ru"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Резервные копии</title>'
        '<form method="post" action="'+BASE+'/session"><input type="hidden" name="ticket" value="'+ticket+'">'
        '<noscript><button>Открыть резервные копии</button></noscript></form>'
        '<script>document.forms[0].submit()</script></html>')
    return p.response(start,form,headers=[
        ('Referrer-Policy','strict-origin'),
        ('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; form-action "+BASE+"; base-uri 'none'; frame-ancestors 'none'")])

def accept(env,start):
    origin = env.get('HTTP_ORIGIN','')
    if origin not in ORIGINS | {BASE} or env['REQUEST_METHOD']!='POST':
        return bad(start)
    size = int(env.get('CONTENT_LENGTH') or '0')
    if not 0 < size < 256:
        return bad(start)
    value = parse_qs(env['wsgi.input'].read(size).decode('ascii','replace')).get('ticket',[''])[0]
    if not re.fullmatch('[a-zA-Z0-9_-]{43}',value):
        return bad(start)
    now = int(time.time())
    with runtime.control() as db:
        ensure(db)
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('''SELECT * FROM backup_sessions WHERE token=? AND destination IS NOT NULL
                            AND expires>? AND agent=? AND origin=?''',
                         (p.digest(value),now,agent(env),origin[8:].split(':')[0])).fetchone()
        if not row:
            return bad(start)
        db.execute('DELETE FROM backup_sessions WHERE token=?',(row['token'],))
        active = owner(row['parent'])
        if not active:
            return bad(start)
        key = secrets.token_urlsafe(32)
        expiry = min(int(active['expires']),now+8*3600)
        db.execute('INSERT INTO backup_sessions VALUES(?,?,?,?,NULL,NULL)',
                   (p.digest(key),row['parent'],expiry,agent(env)))
    cookie = f'{COOKIE}={key}; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age={expiry-now}'
    return p.redirect(start,'/?connected' if origin==BASE else row['destination'],cookie)

def current(env):
    cookies = SimpleCookie()
    try:
        cookies.load(env.get('HTTP_COOKIE',''))
    except CookieError:
        return None
    if COOKIE not in cookies:
        return None
    with runtime.control() as db:
        ensure(db)
        return db.execute('''SELECT * FROM backup_sessions WHERE token=? AND destination IS NULL
                             AND expires>? AND agent=?''',
                          (p.digest(cookies[COOKIE].value),time.time(),agent(env))).fetchone()

def dispatch(env,start):
    path = env.get('PATH_INFO','/')
    method = env.get('REQUEST_METHOD')
    if path == '/session':
        return accept(env,start)
    row = current(env)
    active = owner(row['parent']) if row else None
    if not active:
        return bad(start,method=='GET' and path in ('/',ENTRY) and not env.get('QUERY_STRING'))
    if path=='/' and method=='GET' and env.get('QUERY_STRING')=='connected':
        return p.redirect(start,'/')
    if method=='POST' and env.get('HTTP_ORIGIN')!=BASE:
        return p.response(start,'','403 Forbidden')
    if path=='/admin/logout' and method=='POST':
        with p.database() as db:
            db.execute('DELETE FROM admin_sessions WHERE token=? AND login=?',(row['parent'],OWNER))
        with runtime.control() as db:
            db.execute('DELETE FROM backup_sessions WHERE parent=?',(row['parent'],))
        return p.response(start,'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url='
            +HOME+'/login"><a href="'+HOME+'/login">Войти заново</a>',
            headers=[('Set-Cookie',COOKIE+'=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Strict')])
    if path=='/public/feedback-qr.png' and method=='GET':
        import public_feedback
        return public_feedback.route(env,start) or bad(start)
    if method=='GET' and path in ('/portal.css','/college.png','/college-dark.svg'):
        mime = {'/portal.css':'text/css; charset=utf-8','/college.png':'image/png','/college-dark.svg':'image/svg+xml'}[path]
        return p.response(start,(p.ROOT/path[1:]).read_bytes(),content_type=mime)
    if path not in ('/',ENTRY,DOWNLOAD):
        return bad(start)
    translated = dict(env, PATH_INFO=ENTRY if path=='/' else path)
    translated['backup.key'] = row['token']
    translated['backup.owner'] = active
    return runtime.wrap(translated,start,lambda e,s:bad(s))

def page(start,active,body,title,status):
    import site_navigation
    header = site_navigation.header(('staff',active['login']),{'HTTP_HOST':HOST,'PATH_INFO':ENTRY})
    header = header.replace('href="/admin/backups"','href="'+BASE+'/"').replace('href="/','href="'+ADMIN+'/')
    body = body.replace('href="/login"','href="'+HOME+'/login"')
    layout = header + '<main class="catalog backups-page"><h1>'+html.escape(title)+'</h1>'+body+'</main>'
    for name in ('interface-polish','community-ui','student-faces','navigation-ui','avatar-extras','avatar-menu-layout'):
        part = (p.ROOT/(name+'.html')).read_text()
        layout += ''.join(re.findall(r'<style\b.*?</style>',part,re.S))
    source = p.page(title,layout).replace((p.ROOT/'communications.html').read_text(),'')
    return p.response(start,source,status)
