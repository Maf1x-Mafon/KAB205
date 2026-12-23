import os,secrets,time
from pathlib import Path
import portal as p

def route(env,start):
 if os.environ.get('KAB205_TEST_MODE')!='1':return None
 path=env.get('PATH_INFO','/')
 if path=='/student/login':
  env['PATH_INFO']='/login'
  return None
 if path not in ('/','/login'):return None
 import management
 if management.identity(env) or p.user_for(p.get_cookie(env)):return p.redirect(start,'/modules')
 error=''
 if env['REQUEST_METHOD']=='POST':
  if env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
  try:
   import courses
   data=courses.data(env,2048)
   expected=(p.ROOT/'private/test-key.sha256').read_text().strip()
   if secrets.compare_digest(p.digest(data.get('key','')),expected):
    token=secrets.token_urlsafe(32)
    with p.database() as db:
     db.execute("INSERT OR IGNORE INTO administrators(login) VALUES('testadmin')")
     db.execute('INSERT INTO admin_sessions VALUES(?,?,?)',(p.digest(token),'testadmin',int(time.time())+28800))
    return p.redirect(start,'/modules',f'__Host-kab205-admin={token}; Path=/; Max-Age=28800; HttpOnly; Secure; SameSite=Strict')
   error='Ключ не подошёл.'
  except (ValueError,OSError):error='Не удалось проверить ключ.'
 return page(start,error,'400 Bad Request' if error else '200 OK')

def page(start,error='',status='200 OK'):
 import html
 body='<main class="auth"><aside class="cover"><img class="college" src="/college.png" alt="Колледж Царицыно"><div class="cover-copy"><h2>Тестовая площадка</h2><p>Проверка новых возможностей учебного портала</p></div></aside><section class="form-area"><div class="form-wrap"><p class="eyebrow">TEST</p><h1>Ключ администратора</h1><p role="alert">'+html.escape(error)+'</p><form method="post" action="/login"><label>Вставьте ключ<input type="password" name="key" required autofocus autocomplete="off"></label><button>Войти</button></form><p class="alternate"><a href="/student/login">Войти как тестовый студент</a> · <a href="/register">Регистрация</a></p></div></section></main>'
 return p.response(start,p.page('Тестовый вход',body+p.password_tools),status)
