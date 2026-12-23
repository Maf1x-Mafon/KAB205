import html,secrets,time,re
from http.cookies import SimpleCookie
from urllib.parse import parse_qs
import portal as p
COOKIE='__Host-kab205-recovery'

def setup():
 with p.database() as db:
  db.execute("""CREATE TABLE IF NOT EXISTS password_requests(id INTEGER PRIMARY KEY,account INTEGER NOT NULL,token TEXT NOT NULL UNIQUE,salt BLOB,verifier BLOB,status TEXT NOT NULL,created INTEGER NOT NULL,expires INTEGER NOT NULL,decided_by TEXT,decided INTEGER)""")

def browser_request(env):
 c=SimpleCookie()
 try:c.load(env.get('HTTP_COOKIE',''))
 except Exception:return None
 token=c.get(COOKIE)
 if not token:return None
 with p.database() as db:return db.execute('SELECT * FROM password_requests WHERE token=? AND expires>?',(p.digest(token.value),time.time())).fetchone()

def view(start,stage='email',error='',status='200 OK',cookie=None,request_id=None):
 title={'email':'Восстановление пароля','password':'Задайте новый пароль','pending':'Заявка на рассмотрении','approved':'Пароль изменён','rejected':'Заявка отклонена'}.get(stage,'Восстановление пароля')
 if stage=='email':fields='<input type="hidden" name="stage" value="email"><label>Почта регистрации<input type="email" name="email" autocomplete="email" required maxlength="254"></label><button>Продолжить</button>'
 elif stage=='password':fields='<input type="hidden" name="stage" value="password"><label>Новый пароль<input type="password" name="password" autocomplete="new-password" required maxlength="256"></label><label>Повторите пароль<input type="password" name="repeat" autocomplete="new-password" required maxlength="256"></label><button>Отправить заявку</button>'
 else:fields=''
 messages={'pending':'Преподаватель или администратор должен подтвердить смену пароля. До решения действует прежний пароль.','approved':'Теперь можно войти с новым паролем.','rejected':'Смена пароля не одобрена. Обратитесь к преподавателю.'}
 body='<main class="auth"><aside class="cover"><img class="college" src="/college.png" alt="Колледж Царицыно"><div class="cover-copy"><h2>Восстановление доступа</h2><p>Через преподавателя или администратора</p></div></aside><section class="form-area"><div class="form-wrap"><h1>'+title+'</h1>'
 if error:body+='<p class="error" role="alert">'+html.escape(error)+'</p>'
 if stage in messages:body+='<p role="status">'+messages[stage]+'</p>'
 if fields:
  if stage=='password':fields+=f'<input type="hidden" name="request_id" value="{int(request_id)}">'
  body+='<form method="post" action="/recover">'+fields+'</form>'
 if stage=='email' and request_id:
  body+=f'<p class="alternate"><a href="/recover?request={int(request_id)}">Проверить отправленную заявку</a></p>'
 if stage in ('pending','password'):body+='<p class="alternate"><a href="/recover">Начать заново</a></p>'
 body+='<p class="alternate"><a href="/login">Ко входу</a></p></div></section></main>'+p.password_tools
 if stage=='pending':body+='<script>setTimeout(()=>location.reload(),10000)</script>'
 return p.response(start,p.page(title,body),status,headers=[('Set-Cookie',cookie)] if cookie else [])

def count():
 with p.database() as db:return db.execute("SELECT count(*) FROM password_requests WHERE status='pending' AND expires>?",(time.time(),)).fetchone()[0]

def adminpage(start,notice=''):
 import management as m,backup_notices
 with p.database() as db:
  rows=db.execute("SELECT q.id,q.created,q.expires,a.email,r.name,r.group_code FROM password_requests q JOIN accounts a ON a.id=q.account JOIN roster r ON r.id=a.roster_id WHERE q.status='pending' AND q.expires>? ORDER BY q.created",(time.time(),)).fetchall()
 body=m.navbar()+'<main class="catalog notifications-page"><h1>Уведомления</h1><p role="status">'+html.escape(notice)+'</p><p class="hint">Перед одобрением сверьте личность студента. Новый пароль скрыт.</p>'
 body+='<div class="notification-columns"><section class="password-notifications"><h2>Смена пароля студентов</h2>'
 if not rows:body+='<p>Ожидающих заявок нет.</p>'
 for r in rows:
  body+=f'<article class="module reset-request"><div class="module-body"><h2>{html.escape(r["name"])}</h2><p>{html.escape(r["group_code"])} · {html.escape(r["email"])}</p><p>Заявка от {m.date_label(r["created"])} · действует до {m.date_label(r["expires"])}</p><form method="post"><input type="hidden" name="id" value="{r["id"]}"><button name="decision" value="approve">Разрешить</button> <button class="secondary" name="decision" value="reject">Отклонить</button></form></div></article>'
 body+='</section>'+backup_notices.section(m.ADMIN_CONTEXT.get())+'</div>'
 return p.response(start,p.page('Уведомления',body+'</main>'))

def route(env,start,active):
 path=env['PATH_INFO'];method=env['REQUEST_METHOD']
 if path not in ('/recover','/admin/password-requests'):return None
 if path.startswith('/admin/'):
  if not active:return p.redirect(start,'/login')
  if method=='GET':return adminpage(start)
  if method!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
  try:
   import courses
   data=courses.data(env,2048)
   if data.get('action') in ('backup-notices-read','backup-notices-clear'):
    import backup_notices
    handler=backup_notices.clear if data['action']=='backup-notices-clear' else backup_notices.mark_seen
    if not handler(active,int(data['through'])):return p.response(start,'','403 Forbidden')
    return p.redirect(start,path)
   ident=int(data['id']);decision=data['decision']
   if decision not in ('approve','reject'):raise ValueError()
   now=int(time.time())
   with p.database() as db:
    db.execute('BEGIN IMMEDIATE')
    row=db.execute("SELECT * FROM password_requests WHERE id=? AND status='pending' AND expires>?",(ident,now)).fetchone()
    if not row:return adminpage(start,'Заявка уже обработана или истекла.')
    if decision=='approve':
     db.execute('UPDATE accounts SET salt=?,password_hash=? WHERE id=?',(row['salt'],row['verifier'],row['account']))
     import admin_settings
     admin_settings.revoke_student_credentials(db,row['account'],active,exclude=ident)
    db.execute('UPDATE password_requests SET status=?,salt=NULL,verifier=NULL,decided_by=?,decided=? WHERE id=?',('approved' if decision=='approve' else 'rejected',active['login'],now,ident))
   return p.redirect(start,path)
  except (ValueError,KeyError):return adminpage(start,'Проверьте заявку.')
 if method=='GET':
  row=browser_request(env)
  request=parse_qs(env.get('QUERY_STRING','')).get('request',[''])[0]
  clear=f'{COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict'
  if row and request==str(row['id']) and row['status'] in ('pending','approved','rejected'):
   return view(start,row['status'],cookie=None if row['status']=='pending' else clear)
  # A fresh visit always starts with the email, even on a shared classroom computer.
  if row and row['status']=='pending':return view(start,request_id=row['id'])
  return view(start,cookie=clear if row else None)
 if method!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
 if not p.limit(env):return view(start,error='Слишком много попыток. Попробуйте позже.',status='429 Too Many Requests')
 try:
  import courses
  data=courses.data(env,4096)
  if data.get('stage')=='email':
   email=data.get('email','').strip().casefold()
   if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254:raise ValueError('Проверьте адрес почты.')
   with p.database() as db:
    account=db.execute('SELECT id FROM accounts WHERE email=?',(email,)).fetchone()
    if not account:raise ValueError('Проверьте почту регистрации или обратитесь к преподавателю.')
    token=secrets.token_urlsafe(32);now=int(time.time())
    db.execute("DELETE FROM password_requests WHERE expires<=?",(now,))
    request_id=db.execute("INSERT INTO password_requests(account,token,status,created,expires) VALUES(?,?,'draft',?,?)",(account[0],p.digest(token),now,now+86400)).lastrowid
   return view(start,'password',request_id=request_id,cookie=f'{COOKIE}={token}; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Strict')
  row=browser_request(env)
  if not row or row['status']!='draft' or data.get('stage')!='password' or data.get('request_id')!=str(row['id']):return view(start,error='Начните восстановление заново.')
  password=data.get('password','')
  if len(password)>256:raise ValueError('Пароль слишком длинный.')
  error=p.new_password_error(password,data.get('repeat',''))
  if error:return view(start,'password',error,request_id=row['id'])
  salt=secrets.token_bytes(16)
  with p.database() as db:
   if db.execute("SELECT count(*) FROM password_requests WHERE account=? AND status='pending' AND expires>?",(row['account'],time.time())).fetchone()[0]>=3:raise ValueError('Заявка уже ожидает рассмотрения. Обратитесь к преподавателю.')
   updated=db.execute("UPDATE password_requests SET salt=?,verifier=?,status='pending',created=? WHERE id=? AND token=? AND status='draft' AND expires>unixepoch()",(salt,p.password_hash(password,salt),int(time.time()),row['id'],row['token']))
   if not updated.rowcount:raise ValueError('Начните восстановление заново.')
  return p.redirect(start,'/recover?request='+str(row['id']))
 except (ValueError,KeyError) as e:return view(start,error=str(e))
