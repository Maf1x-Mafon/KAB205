import io,time
from urllib.parse import parse_qs
import portal as p

def setup():
 with p.database() as db:db.execute('CREATE TABLE IF NOT EXISTS login_failures(identity TEXT PRIMARY KEY,failures INTEGER NOT NULL,until INTEGER NOT NULL)')

def blocked(start,until):
 remaining=max(1,int(until-time.time()))
 return p.response(start,p.page('Вход временно ограничен','<main class="form-area"><div class="form-wrap"><h1>Пять неудачных попыток</h1><p>Повторите вход через 5 минут.</p><a class="button" href="/login">Вернуться ко входу</a></div></main>', placeholder=True),'429 Too Many Requests',headers=[('Retry-After',str(remaining))])

def application(env,start,core):
 path=env.get('PATH_INFO','')
 if env.get('_login_guard') or env.get('REQUEST_METHOD')!='POST' or path not in ('/login','/student/login','/admin/login'):return core(env,start)
 try:
  size=int(env.get('CONTENT_LENGTH','0'))
  if not 0<size<=8192:return core(env,start)
  raw=env['wsgi.input'].read(size);env=dict(env);env['wsgi.input']=io.BytesIO(raw);env['_login_guard']=True
  fields=parse_qs(raw.decode('utf-8'),max_num_fields=16)
 except (ValueError,UnicodeError):return p.response(start,'Некорректный запрос','400 Bad Request')
 name=fields.get('email',fields.get('login',['']))[0].strip().casefold()
 if name=='staffalias':name='staffmember'
 if 'key' in fields:name='test-key'
 source=env.get('HTTP_X_REAL_IP') or env.get('REMOTE_ADDR','')
 identity=p.digest(source+'|'+name)
 now=int(time.time())
 with p.database() as db:
  db.execute('DELETE FROM login_failures WHERE until<=?',(now,))
  previous=db.execute('SELECT failures,until FROM login_failures WHERE identity=?',(identity,)).fetchone()
 if previous and previous['failures']>=5:return blocked(start,previous['until'])
 response=[]
 body=core(env,lambda status,headers:response.append((status,headers)))
 status,headers=response[0]
 if status.startswith(('400','401')):
  with p.database() as db:
   row=db.execute('INSERT INTO login_failures VALUES(?,1,?) ON CONFLICT(identity) DO UPDATE SET failures=failures+1,until=CASE WHEN login_failures.failures>=4 THEN excluded.until ELSE login_failures.until END RETURNING failures,until',(identity,now+300)).fetchone()
  if row['failures']>=5:return blocked(start,row['until'])
 elif status.startswith(('200','303')) and (any(k.lower()=='set-cookie' for k,v in headers) or b'session/accept' in b''.join(body)):
  with p.database() as db:db.execute('DELETE FROM login_failures WHERE identity=?',(identity,))
 start(status,headers)
 return body
