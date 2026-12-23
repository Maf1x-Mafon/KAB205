"""Owner-managed staff identities. Personal keys replace configured passwords."""
import base64,hashlib,hmac,html,json,os,re,secrets,time
from urllib.parse import parse_qs
import portal as p
OWNER='portalowner'
DAY=86400
ROLES={'admin':'Администратор','teacher':'Преподаватель СПО','external':'Внештатный аккаунт'}

def setup():
 with p.database() as db:
  db.execute('BEGIN IMMEDIATE')
  db.execute('''CREATE TABLE IF NOT EXISTS staff_accounts(
   login TEXT PRIMARY KEY REFERENCES administrators(login),
   name TEXT NOT NULL DEFAULT '',role TEXT NOT NULL CHECK(role IN ('owner','admin','teacher','external')),
   kind TEXT NOT NULL CHECK(kind IN ('staff','external')),disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1)),
   key_enabled INTEGER NOT NULL DEFAULT 0 CHECK(key_enabled IN (0,1)),rotation_epoch INTEGER NOT NULL DEFAULT 0,
   key_version TEXT NOT NULL DEFAULT '')''')
  for row in db.execute('SELECT login FROM administrators').fetchall():
   login=row[0];role='owner' if login==OWNER else ('teacher' if login=='staffmember' else 'admin')
   db.execute('INSERT OR IGNORE INTO staff_accounts(login,role,kind) VALUES(?,?,?)',(login,role,'staff'))
 secret()

def secret():
 path=p.ROOT/'private/staff-auth.key'
 try:raw=path.read_bytes()
 except FileNotFoundError:
  raw=secrets.token_bytes(32)
  try:
   fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'wb') as out:out.write(raw)
  except FileExistsError:raw=path.read_bytes()
 if len(raw)!=32:raise RuntimeError('Invalid staff authentication configuration')
 return raw

def profile(login,db=None):
 if db is not None:return db.execute('SELECT * FROM staff_accounts WHERE login=?',(login,)).fetchone()
 with p.database() as conn:return profile(login,conn)

def known(login):
 with p.database() as db:return bool(db.execute('SELECT 1 FROM administrators WHERE login=?',(login,)).fetchone())

def current_key(row,now=None):
 now=int(time.time()) if now is None else int(now)
 epoch=row['rotation_epoch']
 if not row['key_enabled'] or epoch<=0 or now<epoch:raise ValueError('Ключ не настроен')
 bucket=(now-epoch)//DAY
 payload=json.dumps(['staff-personal-key-v1',row['login'],row['key_version'],epoch,bucket],separators=(',',':')).encode()
 raw=hmac.new(secret(),payload,hashlib.sha256).digest()[:24]
 encoded=base64.b32encode(raw).decode().rstrip('=')
 return '-'.join(encoded[i:i+5] for i in range(0,len(encoded),5)),epoch+(bucket+1)*DAY

def check_key(row,value,now=None):
 if not row or row['disabled'] or not row['key_enabled']:return False
 try:expected,_=current_key(row,now)
 except ValueError:return False
 return hmac.compare_digest(hashlib.sha256(expected.encode()).digest(),hashlib.sha256(value.strip().encode()).digest())

def revoke(db,login):
 db.execute('DELETE FROM admin_transfers WHERE session IN (SELECT token FROM admin_sessions WHERE login=?)',(login,))
 db.execute('DELETE FROM admin_sessions WHERE login=?',(login,))
 db.execute("DELETE FROM disk_sessions WHERE kind='staff' AND subject=?",(login,))
 db.execute("DELETE FROM disk_tickets WHERE kind='staff' AND subject=?",(login,))
 db.execute("DELETE FROM site_returns WHERE kind='staff' AND subject=?",(login,))
 db.execute('DELETE FROM admin_claims WHERE login=?',(login,))

def fields(env):
 try:n=int(env.get('CONTENT_LENGTH','0'))
 except ValueError:raise ValueError('Некорректный запрос')
 if not 0<n<=8192:raise ValueError('Некорректный запрос')
 return {k:v[0] for k,v in parse_qs(env['wsgi.input'].read(n).decode('utf-8'),max_num_fields=16).items()}

def mutate(d):
 d.pop('_activation_token',None)
 action=d.get('action','');login=d.get('login','').strip().casefold()
 if not re.fullmatch(r'[a-z][a-z0-9_.-]{2,79}',login):raise ValueError('Логин: 3–80 латинских букв, цифр, точек, дефисов или подчёркиваний')
 if login=='staffalias':raise ValueError('Этот логин зарезервирован как псевдоним staffmember')
 if login==OWNER:raise ValueError('Учётная запись владельца защищена от изменения в этом разделе')
 with p.database() as db:
  db.execute('BEGIN IMMEDIATE')
  row=profile(login,db)
  if action=='create':
   if row or db.execute('SELECT 1 FROM administrators WHERE login=?',(login,)).fetchone():raise ValueError('Этот логин уже занят')
   role=d.get('role','');name=d.get('name','').strip()
   if role not in ROLES or not name or len(name)>160:raise ValueError('Проверьте имя и роль')
   password=d.get('password','');mode=d.get('auth','key')
   if mode not in ('key','password','first'):raise ValueError('Выберите способ входа')
   if mode=='password':
    error=p.new_password_error(password,d.get('repeat',''))
    if error:raise ValueError(error)
   salt=secrets.token_bytes(16)
   verifier=None if mode=='first' else p.password_hash(password if mode=='password' else secrets.token_urlsafe(48),salt)
   db.execute('INSERT INTO administrators(login,salt,verifier) VALUES(?,?,?)',(login,salt,verifier))
   if mode=='first':
    token=secrets.token_urlsafe(32);db.execute('UPDATE administrators SET invitation=? WHERE login=?',(p.digest(token),login));d['_activation_token']=token
   db.execute('INSERT INTO staff_accounts VALUES(?,?,?,?,0,?,?,?)',(login,name,role,'external' if role=='external' else 'staff',int(mode=='key'),int(time.time()),secrets.token_hex(16)))
  elif not row:raise ValueError('Учётная запись не найдена')
  else:change(db,row,d)
 return d.get('new_login',login).strip().casefold() if action=='save' else login

def change(db,row,d):
 login=row['login'];action=d.get('action','')
 if action=='save':
  role=d.get('role','');name=d.get('name','').strip();new=d.get('new_login',login).strip().casefold()
  if role not in ROLES or not name or len(name)>160 or not re.fullmatch(r'[a-z][a-z0-9_.-]{2,79}',new) or new in (OWNER,'staffalias'):raise ValueError('Проверьте имя, логин и роль')
  if new!=login and db.execute('SELECT 1 FROM administrators WHERE login=?',(new,)).fetchone():raise ValueError('Этот логин уже занят')
  revoke(db,login)
  if new!=login:
   # Historical exercise references retain the old disabled identity.
   old=db.execute('SELECT salt,verifier FROM administrators WHERE login=?',(login,)).fetchone()
   db.execute('INSERT INTO administrators(login,salt,verifier) VALUES(?,?,?)',(new,old['salt'],old['verifier']))
   db.execute('INSERT INTO staff_accounts VALUES(?,?,?,?,?,?,?,?)',(new,name,role,'external' if role=='external' else 'staff',row['disabled'],row['key_enabled'],int(time.time()),secrets.token_hex(16)))
   db.execute('UPDATE staff_accounts SET disabled=1,key_enabled=0 WHERE login=?',(login,))
  else:db.execute('UPDATE staff_accounts SET name=?,role=?,kind=? WHERE login=?',(name,role,'external' if role=='external' else 'staff',login))
 elif action=='invite':
  if row['disabled'] or row['key_enabled'] or row['role']=='owner':
   raise ValueError('Приглашение недоступно для этого аккаунта.')
  token=secrets.token_urlsafe(32)
  changed=db.execute('UPDATE administrators SET invitation=? WHERE login=? AND verifier IS NULL',(p.digest(token),login))
  if changed.rowcount!=1:raise ValueError('Пароль уже установлен. Обновите страницу.')
  d['_activation_token']=token
 elif action=='disable':
  disabled=d.get('disabled','')
  if disabled not in ('0','1'):raise ValueError('Проверьте состояние доступа')
  db.execute('UPDATE staff_accounts SET disabled=? WHERE login=?',(int(disabled),login));revoke(db,login)
 elif action in ('key','rotate'):
  if action=='rotate' and not row['key_enabled']:raise ValueError('Сначала включите вход по ключу')
  db.execute('UPDATE administrators SET invitation=NULL WHERE login=?',(login,))
  db.execute('UPDATE staff_accounts SET key_enabled=1,rotation_epoch=?,key_version=? WHERE login=?',(int(time.time()),secrets.token_hex(16),login));revoke(db,login)
 elif action=='password':
  password=d.get('password','');error=p.new_password_error(password,d.get('repeat',''))
  if error:raise ValueError(error)
  salt=secrets.token_bytes(16)
  db.execute('UPDATE administrators SET salt=?,verifier=?,invitation=NULL WHERE login=?',(salt,p.password_hash(password,salt),login))
  db.execute('UPDATE staff_accounts SET key_enabled=0,key_version=? WHERE login=?',(secrets.token_hex(16),login));revoke(db,login)
 else:raise ValueError('Неизвестное действие')

def options(selected='admin'):
 return ''.join('<option value="'+k+'"'+(' selected' if k==selected else '')+'>'+v+'</option>' for k,v in ROLES.items())

def form(login,action,body):
 hidden='<input type="hidden" name="login" value="'+html.escape(login,quote=True)+'">' if login else ''
 return '<form method="post">'+hidden+'<input type="hidden" name="action" value="'+action+'">'+body+'</form>'

def route(env,start):
 if env.get('PATH_INFO')!='/admin/staff':return None
 import management as m,admin_domain
 active=m.identity(env)
 if not active or active['login']!=OWNER:return p.response(start,'Доступ запрещён','403 Forbidden')
 status='200 OK';notice=''
 if env['REQUEST_METHOD']=='POST':
  if env.get('HTTP_ORIGIN') not in (p.ORIGIN,admin_domain.ADMIN):return p.response(start,'Доступ запрещён','403 Forbidden')
  try:
    submitted=fields(env)
    login=mutate(submitted)
    if submitted.get('_activation_token'):
     from urllib.parse import urlencode
     notice='Одноразовая ссылка для первого входа ('+login+'). Передайте её лично сотруднику. '+admin_domain.MAIN+'/login/setup?'+urlencode({'login':login,'invite':submitted['_activation_token']})
     status='200 OK'
    else:
     return p.redirect(start,'/admin/staff#staff-'+login)
  except (ValueError,UnicodeError) as error:notice=str(error);status='400 Bad Request'
  except Exception:notice='Не удалось сохранить. Проверьте данные и уникальность логина.';status='400 Bad Request'
 elif env['REQUEST_METHOD']!='GET':return p.response(start,'','405 Method Not Allowed')
 with p.database() as db:rows=db.execute('SELECT s.*, a.verifier IS NULL AS needs_password, a.invitation IS NOT NULL AS invited FROM staff_accounts s JOIN administrators a ON a.login=s.login ORDER BY s.disabled,s.login').fetchall()
 out=m.navbar()+'<main class="catalog staff-page"><a href="/admin">← Управление</a><h1>Управление администраторами, преподавателями и внештатными аккаунтами</h1><p role="status">'+html.escape(notice)+'</p><p>Персональный ключ заменяет пароль и меняется каждые 24 часа от момента включения или принудительной замены. Текущий ключ виден только старшему администратору. Изменение реквизитов, роли или доступа завершает сеансы аккаунта.</p><section class="profile-card"><h2>Создать аккаунт</h2>'+form('','create','<label>Логин<input name="login" required pattern="[a-z][a-z0-9_.-]{2,79}" maxlength="80" autocomplete="off"></label><label>Полные ФИО<input name="name" required maxlength="160"></label><label>Роль<select name="role">'+options()+'</select></label><label>Способ входа<select name="auth"><option value="key">Персональный ключ</option><option value="password">Пароль</option><option value="first">Задать пароль при первом входе</option></select></label><label>Пароль (для входа по паролю)<input type="password" name="password" autocomplete="new-password" maxlength="256"></label><label>Повторите пароль<input type="password" name="repeat" autocomplete="new-password" maxlength="256"></label><button>Создать аккаунт</button>')+'</section>'
 rows=sorted(rows,key=lambda row:(row['login']!=OWNER,row['disabled'],row['login']))
 for row in rows:
  login=row['login'];safe=html.escape(login,quote=True)
  display=row['name'] if row['name'] and row['name']!=login else m.ADMIN_PROFILES.get(login,(login,''))[0]
  out+='<section class="profile-card" id="staff-'+safe+'"><h2>'+html.escape(display)+'</h2><p>'+safe+' · '+('Старший администратор' if login==OWNER else ROLES[row['role']])+' · '+('Отключён' if row['disabled'] else ('Ожидает активации' if row['invited'] else 'Не активирован') if row['needs_password'] and not row['key_enabled'] else 'Доступ открыт')+'</p>'
  if login==OWNER:out+='<p>Защищённая учётная запись старшего администратора. Существующий пароль сохранён.</p></section>';continue
  if row['needs_password'] and not row['key_enabled'] and not row['disabled']:
   label='Заменить одноразовую ссылку' if row['invited'] else 'Создать ссылку для первого входа'
   hint='Прежняя ссылка перестанет действовать.' if row['invited'] else 'Пароль ещё не задан. Сотрудник установит его по одноразовой ссылке.'
   out+=form(login,'invite','<p>'+hint+'</p><button type="submit">'+label+'</button>')
  out+=form(login,'save','<label>Логин<input name="new_login" value="'+safe+'" required maxlength="80"></label><label>Полные ФИО<input name="name" value="'+html.escape(display,quote=True)+'" required maxlength="160"></label><label>Роль<select name="role">'+options(row['role'])+'</select></label><button>Сохранить аккаунт</button>')
  if row['key_enabled']:
   key,expires=current_key(row)
   from datetime import datetime
   from zoneinfo import ZoneInfo
   deadline=datetime.fromtimestamp(expires,ZoneInfo('Europe/Moscow')).strftime('%d.%m.%Y %H:%M:%S МСК')
   out+='<div class="staff-key"><p>Текущий персональный ключ · действует до '+deadline+'</p><code>'+key+'</code></div>'+form(login,'rotate','<button class="secondary">Заменить ключ сейчас</button>')
  else:out+=form(login,'key','<button class="secondary">Включить персональный ключ</button>')
  out+='<details><summary>Установить пароль и использовать его вместо ключа</summary>'+form(login,'password','<label>Новый пароль<input type="password" name="password" required autocomplete="new-password" maxlength="256"></label><label>Повторите пароль<input type="password" name="repeat" required autocomplete="new-password" maxlength="256"></label><button>Установить пароль</button>')+'</details>'
  out+=form(login,'disable','<input type="hidden" name="disabled" value="'+str(int(not row['disabled']))+'"><button class="secondary">'+('Включить аккаунт' if row['disabled'] else 'Отключить аккаунт')+'</button>')+'</section>'
 out+='</main><style>.staff-page h1,.staff-page [role=status]{overflow-wrap:anywhere}.staff-page form{display:grid;gap:12px;margin-block:16px;max-width:640px}.staff-page label{display:grid;gap:6px}.staff-key code{display:block;overflow-wrap:anywhere;white-space:normal;font-size:1.1rem;padding:12px;background:var(--surface,#222);color:var(--text,#fff);border-radius:10px}.staff-page input,.staff-page select{min-width:0;max-width:100%}</style>'+p.password_tools
 return p.response(start,p.page('Управление аккаунтами',out),status,headers=[('Cache-Control','no-store, private'),('Pragma','no-cache'),('Referrer-Policy','no-referrer')])
