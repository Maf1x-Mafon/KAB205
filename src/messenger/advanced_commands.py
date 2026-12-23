"""Validated previews and explicit execution for progress rollback and access changes."""
import json,secrets,time
import portal as p
import academic
import admin_settings,communications,community,management

def preview(start,actor,data):
 action=data['action'];roster=int(data.get('roster',0));course=data.get('course','python')
 with p.database() as db:
  row=db.execute('SELECT r.id,r.name,r.group_code,a.id account FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id WHERE r.id=?',(roster,)).fetchone()
  if not row:raise ValueError('Ученик не найден.')
  item={'action':action,'roster':roster,'account':row['account'],'name':row['name'],'group':row['group_code'],'course':course}
  who=row['name']+' ('+row['group_code']+')'
  if action=='rollback_progress':
   if not row['account']:raise ValueError('У ученика ещё нет аккаунта.')
   if course not in academic.account_modules(db,row['account']):raise ValueError('Выберите модуль учебного плана студента.')
   if course=='python':
    total=management.total();title=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
    current=db.execute('SELECT completed FROM progress WHERE account_id=?',(row['account'],)).fetchone()
   else:
    module=db.execute('SELECT title,lessons FROM extra_courses WHERE id=?',(course,)).fetchone()
    if not module:raise ValueError('Выберите один модуль.')
    total=module['lessons'];title=module['title']
    current=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(course,row['account'])).fetchone()
   lesson=int(data.get('lesson',0))
   if not 1<=lesson<=total:raise ValueError('Номер урока должен быть от 1 до '+str(total)+'.')
   count=current[0] if current else 0
   if lesson-1>count:raise ValueError('Откат не может продвинуть ученика вперёд. Завершено уроков: '+str(count)+'.')
   item.update(lesson=lesson,title=title)
   summary='Вернуть '+who+' к началу урока '+str(lesson)+' модуля «'+title+'»? Завершёнными останутся первые '+str(lesson-1)+' уроков. Ответы начиная с выбранного урока будут сброшены.'
  else:
   summary=('Заблокировать доступ к сайту для ' if action=='block_student' else 'Восстановить доступ к сайту для ')+who+'?'
  token=secrets.token_urlsafe(32)
  db.execute('DELETE FROM command_previews WHERE expires<=?',(time.time(),))
  db.execute('INSERT INTO command_previews VALUES(?,?,?,?)',(p.digest(token),actor,json.dumps(item,ensure_ascii=False),int(time.time())+120))
 return community.reply(start,{'token':token,'summary':summary})

def execute(db,item,actor):
 account=item['account'];action=item['action'];who=item['name']+' ('+item['group']+')'
 if action in ('block_student','unblock_student'):
  blocked=int(action=='block_student')
  db.execute('INSERT INTO student_access VALUES(?,?) ON CONFLICT(roster) DO UPDATE SET blocked=excluded.blocked',(item['roster'],blocked))
  if blocked and account:
   admin_settings.revoke_student_sessions(db,account)
  return ('Доступ заблокирован: ' if blocked else 'Доступ восстановлен: ')+who+'.'
 course=item['course'];target=item['lesson']-1;now=int(time.time())
 if course not in academic.account_modules(db,account):raise ValueError('Учебный план изменился. Выберите модуль заново.')
 if course=='python':
  row=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
  if target>(row[0] if row else 0):raise ValueError('Прогресс изменился. Подготовьте команду заново.')
  admin_settings.reset_work(db,account,course,from_lesson=target)
 else:
  row=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(course,account)).fetchone()
  if target>(row[0] if row else 0):raise ValueError('Прогресс изменился. Подготовьте команду заново.')
  snapshot=db.execute('SELECT payload FROM extra_events WHERE course=? AND account=? AND lesson<=? ORDER BY lesson DESC,id DESC LIMIT 1',(course,account,target)).fetchone() if target else None
  if target and not snapshot:raise ValueError('Не найдена сохранённая работа перед выбранным уроком. Можно выбрать первый урок или другую сохранённую точку.')
  work=json.loads(snapshot['payload']) if snapshot else {}
  work['completed']=target
  native=work.get('native')
  if isinstance(native,dict) and isinstance(native.get('data'),dict):native['data'].update(unlocked=target,current=target,finished=False)
  for key in ('current','unlocked'):
   if key in work:work[key]=target
  if 'finished' in work:work['finished']=False
  revision=admin_settings.revision(db,account,course)+1
  work['__revision']=revision
  db.execute('INSERT INTO work_revision VALUES(?,?,?) ON CONFLICT(account,course) DO UPDATE SET revision=excluded.revision',(account,course,revision))
  db.execute('INSERT INTO extra_work VALUES(?,?,?,?,?) ON CONFLICT(course,account) DO UPDATE SET payload=excluded.payload,completed=excluded.completed,updated=excluded.updated',(course,account,json.dumps(work,ensure_ascii=False),target,now))
  db.execute('DELETE FROM extra_events WHERE course=? AND account=? AND lesson>?',(course,account,target))
  import exercise_time
  exercise_time.reset(db,account,course,None)
 db.execute('DELETE FROM pace_baseline WHERE account=? AND course=?',(account,course))
 db.execute('DELETE FROM lesson_visits WHERE account=? AND course=?',(account,course))
 communications.add_notice(db,account,{'login':actor},'Изменение прогресса','Преподаватель вернул вас к началу урока '+str(item['lesson'])+' модуля «'+item['title']+'».',send_as='system')
 return who+' возвращён к началу урока '+str(item['lesson'])+' модуля «'+item['title']+'».'
