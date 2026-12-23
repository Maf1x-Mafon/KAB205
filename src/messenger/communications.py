"""Student notices and private staff conversations."""
import html
import json
import time
from urllib.parse import urlsplit
import portal as p

def setup():
 with p.database() as db:
  db.executescript('''
   CREATE TABLE IF NOT EXISTS student_notices(id INTEGER PRIMARY KEY,account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,sender TEXT NOT NULL,sender_name TEXT NOT NULL,sender_role TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL,seen INTEGER);
   CREATE INDEX IF NOT EXISTS student_notices_account ON student_notices(account,id);
   CREATE TABLE IF NOT EXISTS staff_messages(id INTEGER PRIMARY KEY,sender TEXT NOT NULL,recipient TEXT NOT NULL,body TEXT NOT NULL,created INTEGER NOT NULL);
   CREATE INDEX IF NOT EXISTS staff_messages_pair ON staff_messages(sender,recipient,id);
  ''')

def public_sender_name(name):
 """Staff display names use surname-first FIO; publish given name/patronymic only."""
 parts=str(name or '').split()
 return ' '.join(parts[1:]) if len(parts)>=3 else ' '.join(parts)

def sender(db,active):
 import management as m,owner_accounts
 row=owner_accounts.profile(active['login'],db)
 name=(row['name'] if row else '') or m.ADMIN_PROFILES.get(active['login'],(active['login'],''))[0]
 role='Администратор' if row and row['role'] in ('owner','admin') else 'Преподаватель СПО'
 return active['login'],public_sender_name(name),role

def add_notice(db,account,active,title,body,send_as='self'):
 if send_as not in ('self','system'):raise ValueError('Неизвестный отправитель.')
 login,name,role=sender(db,active)
 if send_as=='system':name,role='Система','Система'
 db.execute('INSERT INTO student_notices(account,sender,sender_name,sender_role,title,body,created) VALUES(?,?,?,?,?,?,?)',(account,login,name,role,title,body,int(time.time())))

def reset_notice(db,account,active,course,first=None,reason=''):
 if not active:return
 row=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone() if course=='python' else db.execute('SELECT title FROM extra_courses WHERE id=?',(course,)).fetchone()
 title=row[0] if row else 'Учебный модуль'
 point='начала модуля' if first is None or first==0 else 'урока '+str(first+1)
 body='Ваш прогресс в модуле «'+title+'» был сброшен до '+point+'.'
 if reason.strip():body+='\nПричина: '+reason.strip()[:1000]
 add_notice(db,account,active,'Сброс прогресса',body)

def response(start,data,status='200 OK'):
 return p.response(start,json.dumps(data,ensure_ascii=False),status,content_type='application/json',headers=[('Cache-Control','no-store')])

def route(env,start,active):
 path=env.get('PATH_INFO','')
 if not path.startswith('/communications'):return None
 import owner_accounts
 staff=owner_accounts.profile(active['login']) if active else None
 employee=bool(staff and not staff['disabled'] and staff['role']!='external')
 user=None if active else p.user_for(p.get_cookie(env))
 if not employee and not user:return response(start,{'error':'Требуется вход.'},'403 Forbidden')
 method=env.get('REQUEST_METHOD','GET')
 if method not in ('GET','POST'):return response(start,{'error':'Метод не поддерживается.'},'405 Method Not Allowed')
 data={}
 if method=='POST':
  origin=env.get('HTTP_ORIGIN','');host=env.get('HTTP_HOST','').split(':')[0]
  allowed={p.ORIGIN}
  import admin_domain
  allowed.add(admin_domain.ADMIN)
  allowed.update('https://'+host+suffix for suffix in ('',':2053'))
  if origin not in allowed:return response(start,{'error':'Недопустимый источник.'},'403 Forbidden')
  try:
   length=int(env.get('CONTENT_LENGTH','0'))
   if not 0<length<=20000:raise ValueError()
   data=json.loads(env['wsgi.input'].read(length))
   if not isinstance(data,dict):raise ValueError()
  except (ValueError,TypeError):return response(start,{'error':'Некорректный запрос.'},'400 Bad Request')
 with p.database() as db:
  if path=='/communications/info' and method=='GET':
   if employee:
    people=[dict(r) for r in db.execute("SELECT login,name,role FROM staff_accounts WHERE disabled=0 AND role!='external' AND login!=? ORDER BY name",(active['login'],))]
    for person in people:person['name']=public_sender_name(person['name'])
    students=[dict(r) for r in db.execute('SELECT a.id,r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id ORDER BY r.group_code,r.name')]
    import chat_inbox
    unread=chat_inbox.counts(db,active['login'])
    return response(start,{'staff':True,'login':active['login'],'people':people,'students':students,'groups':list(p.GROUPS),'count':unread})
   rows=[dict(r) for r in db.execute('SELECT id,sender_name,sender_role,title,body,created,seen,sender=\'valentine\' AS valentine FROM student_notices WHERE account=? ORDER BY id DESC LIMIT 50',(user['account_id'],))]
   for notice in rows:
    if not notice['valentine']:notice['sender_name']=public_sender_name(notice['sender_name'])
   return response(start,{'staff':False,'notices':rows,'count':sum(not r['seen'] for r in rows)})
  if path=='/communications/clear' and method=='POST' and user:
   import social
   if not social.clear_notices(db,user['account_id'],data):return response(start,{'error':'Проверьте запрос.'},'400 Bad Request')
   return response(start,{'ok':True})
  if path=='/communications/read' and method=='POST' and user:
   ident=data.get('id')
   if type(ident) is not int:return response(start,{'error':'Некорректное уведомление.'},'400 Bad Request')
   db.execute('UPDATE student_notices SET seen=? WHERE id=? AND account=?',(int(time.time()),ident,user['account_id']))
   return response(start,{'ok':True})
  if not employee:return response(start,{'error':'Доступ запрещён.'},'403 Forbidden')
  if path=='/communications/send' and method=='POST':
   title=data.get('title','');body=data.get('body','');target=data.get('target','')
   send_as=data.get('send_as','self')
   if send_as not in ('self','system'):return response(start,{'error':'Выберите отправителя: сотрудник или система.'},'400 Bad Request')
   if not isinstance(title,str) or not isinstance(body,str) or not title.strip() or not body.strip() or len(title)>120 or len(body)>5000:return response(start,{'error':'Заполните заголовок и сообщение.'},'400 Bad Request')
   if target=='all':accounts=db.execute('SELECT id FROM accounts').fetchall()
   elif isinstance(target,str) and target.startswith('group:') and target[6:] in p.GROUPS:accounts=db.execute('SELECT a.id FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?',(target[6:],)).fetchall()
   elif isinstance(target,str) and target.startswith('student:') and target[8:].isdigit():accounts=db.execute('SELECT id FROM accounts WHERE id=?',(int(target[8:]),)).fetchall()
   else:return response(start,{'error':'Выберите получателя.'},'400 Bad Request')
   for account in accounts:add_notice(db,account[0],active,title.strip(),body.strip(),send_as)
   return response(start,{'ok':True,'sent':len(accounts)})
  if path=='/communications/chat':
   from urllib.parse import parse_qs
   peer=data.get('peer') if method=='POST' else parse_qs(env.get('QUERY_STRING','')).get('peer',[''])[0]
   other=db.execute("SELECT login FROM staff_accounts WHERE login=? AND disabled=0 AND role!='external'",(peer,)).fetchone() if isinstance(peer,str) else None
   if not other or peer==active['login']:return response(start,{'error':'Выберите сотрудника.'},'400 Bad Request')
   if method=='POST':
    body=data.get('body','')
    if not isinstance(body,str) or not body.strip() or len(body)>4000:return response(start,{'error':'Введите сообщение до 4000 символов.'},'400 Bad Request')
    db.execute('INSERT INTO staff_messages(sender,recipient,body,created) VALUES(?,?,?,?)',(active['login'],peer,body.strip(),int(time.time())))
   import chat_history
   rows=chat_history.staff_messages(db,active['login'],'dm:'+peer,peer)
   return response(start,{'messages':rows})
 return response(start,{'error':'Не найдено.'},'404 Not Found')
