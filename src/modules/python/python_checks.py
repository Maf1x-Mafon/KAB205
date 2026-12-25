"""Server-verified exercise attempts, hints and private reference answers."""
import json,re,time,threading,hashlib
from pathlib import Path
import portal as p
LIMIT=6
_ready=False;_lock=threading.Lock();_spec_cache=None;_spec_stamp=None

def setup():
 global _ready
 if _ready:return
 with _lock:
  if _ready:return
  with p.database() as db:
   db.executescript('''
   CREATE TABLE IF NOT EXISTS exercise_checks(owner TEXT NOT NULL,exercise TEXT NOT NULL,account INTEGER REFERENCES accounts(id) ON DELETE CASCADE,admin_login TEXT REFERENCES administrators(login) ON DELETE CASCADE,fails INTEGER NOT NULL DEFAULT 0,passed INTEGER NOT NULL DEFAULT 0,updated INTEGER NOT NULL,PRIMARY KEY(owner,exercise));
   CREATE TABLE IF NOT EXISTS exercise_runs(id TEXT PRIMARY KEY,owner TEXT NOT NULL,exercise TEXT NOT NULL,revision INTEGER NOT NULL,source_hash TEXT NOT NULL,created INTEGER NOT NULL,finished INTEGER,outcome TEXT,FOREIGN KEY(owner,exercise) REFERENCES exercise_checks(owner,exercise) ON DELETE CASCADE);
   CREATE INDEX IF NOT EXISTS exercise_runs_created ON exercise_runs(created);
   ''')
   columns={row['name'] for row in db.execute('PRAGMA table_info(exercise_checks)')}
   if 'verified_fails' not in columns:
    db.execute('ALTER TABLE exercise_checks ADD COLUMN verified_fails INTEGER NOT NULL DEFAULT 0')
   if 'passed_code_hash' not in columns:
    db.execute("ALTER TABLE exercise_checks ADD COLUMN passed_code_hash TEXT NOT NULL DEFAULT ''")
   if 'passed_at' not in columns:
    db.execute('ALTER TABLE exercise_checks ADD COLUMN passed_at INTEGER')
  _ready=True

def specs():
 global _spec_cache,_spec_stamp
 file=p.ROOT/'private/courses/python-code-specs.json';stamp=(file.stat().st_mtime_ns,file.stat().st_size)
 if stamp!=_spec_stamp:_spec_cache=json.loads(file.read_text())['tasks'];_spec_stamp=stamp
 return _spec_cache

def reset(db,account,first,last):
 db.execute("DELETE FROM exercise_checks WHERE account=? AND CAST(substr(exercise,1,instr(exercise,'-')-1) AS INTEGER) BETWEEN ? AND ?",(account,first,last))

def hint(key):
 rule=specs()[key]['check'];parts=[]
 names=list(dict.fromkeys(re.findall(r"v\(['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]\)",rule)))
 if names:parts.append('Проверьте, что переменные '+', '.join(names)+' определены и содержат результат по условию.')
 if 'text(' in rule:parts.append('Сверьте вывод print(): число строк, порядок значений и формат вывода.')
 if 'call(' in rule or 'capture(' in rule:parts.append('Функция должна работать не только на примере, но и с другими аргументами.')
 if 'node(' in rule or 'method(' in rule or 'call_used(' in rule:parts.append('Используйте именно конструкцию, метод или функцию, указанную в задании.')
 return ' '.join(parts) or 'Разбейте задачу на шаги: входные данные, преобразование и результат. Сверьте типы данных и проверьте каждую строку отдельно.'

def public_state(key,failed,passed):
 result={'failed':failed,'passed':bool(passed),'limit':LIMIT,'unlocked':failed>=LIMIT,'hint_available':failed>=3}
 if failed>=3:result['hint']=hint(key)
 if failed>=LIMIT:result['reference']=specs()[key]['reference']
 return result

def state(db,owner,key):
 row=db.execute('SELECT verified_fails,passed,passed_code_hash FROM exercise_checks WHERE owner=? AND exercise=?',(owner,key)).fetchone()
 failed=row['verified_fails'] if row else 0;passed=bool(row['passed']) if row else False
 result=public_state(key,failed,passed)
 result['code_hash']=row['passed_code_hash'] if row else ''
 return result

def response(start,data,status='200 OK'):
 return p.response(start,json.dumps(data,ensure_ascii=False),status,content_type='application/json')

def route(env,start,active):
 if env.get('PATH_INFO')!='/python-checks':return None
 import management as m,admin_settings,admin_domain
 setup();who=m.student(env);account=who[0] if who else None;login=None
 with p.database() as db:
  if active:
   login=active['login'];owner='admin:'+login;revision=0
  elif account is not None:
   if not db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:return response(start,{'error':'Модуль недоступен.'},'403 Forbidden')
   owner='student:'+str(account);revision=admin_settings.revision(db,account,'python')
  else:return response(start,{'error':'Войдите в аккаунт.'},'401 Unauthorized')
  if env['REQUEST_METHOD']=='GET':
   rows={r['exercise']:r for r in db.execute('SELECT exercise,verified_fails,passed,passed_code_hash FROM exercise_checks WHERE owner=?',(owner,))}
   tasks={}
   for key,spec in specs().items():
    row=rows.get(key);failed=row['verified_fails'] if row else 0;passed=bool(row['passed']) if row else False
    tasks[key]=public_state(key,failed,passed)
    tasks[key]['code_hash']=row['passed_code_hash'] if row else ''
   return response(start,{'revision':revision,'owner':owner,'account_id':account if not active else None,'tasks':tasks})
 if env['REQUEST_METHOD']!='POST':return response(start,{'error':'Метод не поддерживается.'},'405 Method Not Allowed')
 if env.get('HTTP_ORIGIN') not in (p.ORIGIN,admin_domain.ADMIN):return response(start,{'error':'Недопустимый источник.'},'403 Forbidden')
 try:
  length=int(env.get('CONTENT_LENGTH','0'))
  if not 0<length<=512000:raise ValueError('Слишком большой запрос.')
  data=json.loads(env['wsgi.input'].read(length))
  key=data['exercise'];run=data['run'];action=data['action']
  if data.get('owner')!=owner or (not active and data.get('account_id')!=account):
   return response(start,{'error':'Аккаунт изменился. Обновите страницу.'},'403 Forbidden')
  if data.get('revision')!=revision:
   return response(start,{'error':'Преподаватель изменил данные. Обновите модуль.'},'409 Conflict')
  if action not in ('run','check'):
   return response(start,{'error':'Обновите страницу, чтобы использовать новый компилятор.'},'400 Bad Request')
  if key not in specs() or not re.fullmatch(r'[0-9a-f-]{36}',run):raise ValueError('Проверьте задание.')
  if not active:
   with p.database() as db:
    done=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
    lesson=int(key.split('-')[0]);completed=done[0] if done else 0
    import lesson_grants
    if not lesson_grants.available(lesson_grants.state(db,account,'python'),lesson,completed):
     return response(start,{'error':'Урок пока закрыт.'},'403 Forbidden')
    if completed>=m.total():return response(start,{'error':'Модуль завершён. Доступен только просмотр результатов.'},'403 Forbidden')
  code=data.get('code','');stdin=data.get('input','')
  if not isinstance(code,str) or not code.strip() or len(code)>64000:raise ValueError('Введите код, не более 64 000 символов.')
  if not isinstance(stdin,str) or len(stdin)>8000:raise ValueError('Слишком много входных данных.')
  import python_sandbox
  result=python_sandbox.evaluate(code,stdin,specs()[key]['check'] if action=='check' else None)
  incomplete=code.strip()==specs()[key]['starter'].strip() and re.search(r'(?m)^SyntaxError:',result.get('error','')) is not None
  result['incomplete_starter']=incomplete
  with p.database() as db:
   db.execute('BEGIN IMMEDIATE')
   if account is not None and not active and admin_settings.revision(db,account,'python')!=revision:
    return response(start,{'error':'Обновите модуль.'},'409 Conflict')
   if not active:
    latest=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
    if not lesson_grants.available(lesson_grants.state(db,account,'python'),lesson,latest[0] if latest else 0):
     return response(start,{'error':'Доступ изменился. Обновите модуль.'},'409 Conflict')
   # A student can finish in another tab while the sandbox is running.
   # Check under the same write lock that protects exercise results.
   if not active and db.execute('SELECT 1 FROM progress WHERE account_id=? AND completed>=?',(account,m.total())).fetchone():
    return response(start,{'error':'Модуль завершён. Доступен только просмотр результатов.'},'403 Forbidden')
   now=int(time.time())
   if action=='check':
    digest=hashlib.sha256(json.dumps([code,stdin]).encode()).hexdigest()
    existing=db.execute('SELECT owner,exercise,revision,source_hash FROM exercise_runs WHERE id=?',(run,)).fetchone()
    if existing:
     if tuple(existing)!=(owner,key,revision,digest):raise ValueError('Неверный запуск.')
    else:
     outcome='passed' if result['passed'] else 'failed'
     db.execute('INSERT OR IGNORE INTO exercise_checks(owner,exercise,account,admin_login,updated) VALUES(?,?,?,?,?)',(owner,key,account if not active else None,login,now))
     db.execute('INSERT INTO exercise_runs(id,owner,exercise,revision,source_hash,created,finished,outcome) VALUES(?,?,?,?,?,?,?,?)',(run,owner,key,revision,digest,now,now,outcome))
     if result['passed']:
      digest_code=hashlib.sha256(code.encode()).hexdigest()
      db.execute('''UPDATE exercise_checks SET passed=1,passed_code_hash=?,updated=?,
       passed_at=CASE WHEN passed_code_hash=? AND passed_at IS NOT NULL THEN passed_at ELSE ? END
       WHERE owner=? AND exercise=?''',(digest_code,now,digest_code,time.time_ns()//1_000_000,owner,key))
     else:
      db.execute('UPDATE exercise_checks SET verified_fails=min(?,verified_fails+1),updated=? WHERE owner=? AND exercise=?',(LIMIT,now,owner,key))
     db.execute('DELETE FROM exercise_runs WHERE created<?',(now-3*86400,))
   return response(start,{'state':state(db,owner,key),'result':result})
 except RuntimeError as error:
  return response(start,{'error':str(error)},'503 Service Unavailable')
 except (ValueError,TypeError,KeyError,json.JSONDecodeError) as error:
  return response(start,{'error':str(error)},'400 Bad Request')
