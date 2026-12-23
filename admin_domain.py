import transition_page
import html,secrets,time,os
from urllib.parse import parse_qs,urlsplit
from http.cookies import SimpleCookie
import portal as p
ADMIN=os.environ.get('KAB205_ADMIN_ORIGIN','https://admin.kab205.test')
MAIN=os.environ.get('KAB205_ORIGIN','https://kab205.test')
COOKIE='__Host-kab205-admin'

def transfer_origins():
 # Both public HTTPS listeners serve the same login application. Match exact
 # origins, not Referer prefixes; tickets remain single-use and UA/session bound.
 origins={MAIN}
 parsed=urlsplit(MAIN)
 if parsed.scheme=='https' and parsed.hostname in ('kab205.test','www.kab205.test') and parsed.port in (None,443,2053):
  origins.update('https://'+host+port for host in ('kab205.test','www.kab205.test') for port in ('',':443',':2053'))
 return origins

def setup():
 with p.database() as db:db.execute('CREATE TABLE IF NOT EXISTS admin_transfers(ticket TEXT PRIMARY KEY,session TEXT NOT NULL,agent TEXT NOT NULL,expires INTEGER NOT NULL)')

def finish_login(env,start,login,session):
 host=env.get('HTTP_HOST','').lower();now=int(time.time())
 if ADMIN==MAIN or host==ADMIN.removeprefix('https://').split(':')[0].split(':')[0]:
  with p.database() as db:active=db.execute('SELECT expires FROM admin_sessions WHERE token=? AND login=? AND expires>?',(p.digest(session),login,now)).fetchone()
  if not active:return p.redirect(start,MAIN+'/login')
  age=min(28800,active['expires']-now)
  return p.redirect(start,'/modules',f'{COOKIE}={session}; Path=/; Max-Age={age}; HttpOnly; Secure; SameSite=Strict')
 ticket=secrets.token_urlsafe(32)
 with p.database() as db:
  db.execute('DELETE FROM admin_transfers WHERE expires<=?',(now,))
  db.execute('INSERT INTO admin_transfers VALUES(?,?,?,?)',(p.digest(ticket),p.digest(session),p.digest(env.get('HTTP_USER_AGENT','')),now+90))
 page='<main class="form-area"><div class="form-wrap"><h1>Открываем кабинет</h1><p>Переход к модулям администратора…</p><form method="post" action="'+ADMIN+'/session/accept"><input type="hidden" name="ticket" value="'+html.escape(ticket,quote=True)+'"><button>Продолжить</button></form></div></main><script>document.querySelector("form").submit();</script>'
 return p.response(start,transition_page.page(page),headers=[('Referrer-Policy','strict-origin-when-cross-origin'),('Set-Cookie',f'{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict'),('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; form-action https://admin.kab205.test:2053; base-uri 'none'; frame-ancestors 'none'")])

def route(env,start):
 if ADMIN==MAIN:return None
 host=env.get('HTTP_HOST','').lower();path=env.get('PATH_INFO','/');method=env['REQUEST_METHOD']
 if host=='admin.kab205.test' and path=='/signed-out' and method=='GET':
  body='<main class="form-area"><div class="form-wrap"><h1>Вы вышли из кабинета</h1><p>Открываем страницу входа…</p><a class="button" href="'+MAIN+'/logout/finish">Ко входу</a></div></main><script>location.replace("'+MAIN+'/logout/finish");</script>'
  return p.response(start,p.page('Выход',body))
 if host in ('kab205.test','www.kab205.test') and path=='/logout/finish' and method=='GET':
  cookie=SimpleCookie()
  try:cookie.load(env.get('HTTP_COOKIE',''))
  except Exception:pass
  old=cookie.get(COOKIE)
  with p.database() as db:
   db.execute('DELETE FROM sessions WHERE token_hash=?',(p.digest(p.get_cookie(env)),))
   if old:db.execute('DELETE FROM admin_sessions WHERE token=?',(p.digest(old.value),))
  return p.response(start,b'','303 See Other',headers=[('Location','/login'),('Set-Cookie',p.set_cookie('',0)),('Set-Cookie',f'{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict')])

 if path=='/session/accept':
  origin=env.get('HTTP_ORIGIN','');same_site=env.get('HTTP_SEC_FETCH_SITE') in ('same-site','same-origin')
  if host!='admin.kab205.test' or method!='POST' or not (origin in transfer_origins() or origin in ('','null') and same_site):return p.response(start,'','403 Forbidden')
  try:
   n=int(env.get('CONTENT_LENGTH','0'))
   if not 0<n<=512:raise ValueError()
   ticket=parse_qs(env['wsgi.input'].read(n).decode()).get('ticket',[''])[0]
   now=int(time.time())
   with p.database() as db:
    db.execute('BEGIN IMMEDIATE')
    transfer=db.execute('SELECT * FROM admin_transfers WHERE ticket=? AND expires>?',(p.digest(ticket),now)).fetchone()
    if not transfer or transfer['agent']!=p.digest(env.get('HTTP_USER_AGENT','')):raise ValueError()
    session=db.execute('SELECT login,expires FROM admin_sessions WHERE token=? AND expires>?',(transfer['session'],now)).fetchone()
    if not session:raise ValueError()
    fresh=secrets.token_urlsafe(32)
    db.execute('DELETE FROM admin_transfers WHERE ticket=?',(p.digest(ticket),))
    db.execute('DELETE FROM admin_sessions WHERE token=?',(transfer['session'],))
    expires=min(session['expires'],now+28800)
    db.execute('INSERT INTO admin_sessions VALUES(?,?,?)',(p.digest(fresh),session['login'],expires))
   return p.redirect(start,'/modules',f'{COOKIE}={fresh}; Path=/; Max-Age={expires-now}; HttpOnly; Secure; SameSite=Strict')
  except (ValueError,UnicodeError):return p.redirect(start,MAIN+'/login')
 if host=='admin.kab205.test':
  if path in ('/portal.css','/college.png','/college-dark.svg') or path.startswith(('/python-runtime/','/module-media/')):return None
  if path in ('/login','/register'):return p.redirect(start,MAIN+'/login')
  import management
  if not management.identity(env):return p.redirect(start,MAIN+'/login')
 elif host in ('kab205.test','www.kab205.test'):
  if path=='/admin/login' and method=='POST':return None
  import management
  active=management.identity(env)
  if active and path in ('/','/login','/modules') or active and path.startswith('/admin'):
   c=SimpleCookie();c.load(env.get('HTTP_COOKIE',''))
   return finish_login(env,start,active['login'],c[COOKIE].value)
  if path.startswith('/admin'):
   return p.redirect(start,ADMIN+path+('?' + env['QUERY_STRING'] if env.get('QUERY_STRING') else ''))
 return None
