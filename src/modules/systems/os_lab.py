import json,time,random,re
import module_policy
import portal as p,admin_settings,lesson_grants,module_timing,exercise_time,finish_step,academic
from os_plan import IDS,ORDER,PLANS,SYSTEMS,EXAM,SERVER,DESKTOP,TITLES,DESC
from os_shell import run

from functools import lru_cache

@lru_cache(maxsize=1)
def _missions():
 return json.loads((p.ROOT/'win_missions.json').read_text())

def for_work(rows,work):
 from os_plan import LEGACY_SERVER
 if not rows[0].get('server_lab'):return rows
 old=work.get('previous_server_lessons')
 if old is None:
  old=[i for i in range(len(LEGACY_SERVER)) if str(i) in work.get('answers',{}) or i<work.get('completed',0)]
  work['previous_server_lessons']=old
 return [dict(LEGACY_SERVER[i],title="Архив · "+LEGACY_SERVER[i]["title"]) if i in old and i<len(LEGACY_SERVER) else row for i,row in enumerate(rows)]

def _game_slots(key):
 if key not in (DESKTOP,SERVER):return {}
 prefix='pc' if key==DESKTOP else 'srv'
 return {i:prefix+str(n) for n,i in enumerate((3,7,len(PLANS[key])-1),1)}

def blocked(db,uid,key):
 if key not in IDS:return
 if lesson_grants.forced(db,uid,key):return
 for old in [academic.LINUX]+ORDER[:ORDER.index(key)]:
  row=db.execute('select c.title,c.lessons,w.completed from extra_courses c left join extra_work w on w.course=c.id and w.account=? where c.id=?',(uid,old)).fetchone()
  if not row or (row[2] or 0)<row[1]:return row[0] if row else 'предыдущий модуль'

def register(db):
 assert db.execute('select subject from syllabus where module=?',(academic.LINUX,)).fetchone()[0]==2
 for key in ORDER:
  i=IDS.index(key)
  db.execute('insert into extra_courses values(?,?,?,1,?)',(key,TITLES[i],DESC[i],len(PLANS[key])))
  db.execute('insert into syllabus values(?,2)',(key,))

def page(env,start,active,course,account,profile,tail,review,snapshot):
 import courses,appearance,course_icons,disk_portal
 import course_editor
 key=course['id'];rows=course_editor.plan(key);size=len(rows);exam=key==EXAM
 with p.database() as policy_db:guard=module_policy.enabled(policy_db,key)
 staff=bool(active);student=not staff
 def reply(data,status='200 OK'):return p.response(start,json.dumps(data),status,content_type='application/json',headers=[('Cache-Control','no-store')])
 def deny(msg='Обновите страницу'):return reply(dict(error=msg),'409 Conflict')
 method=env['REQUEST_METHOD']
 if method in ('GET','HEAD'):
  v=re.fullmatch(key+r'/film/([0-9]{1,2})',tail)
  if v and not exam and int(v[1])<size:
   i=int(v[1])
   with p.database() as db:
    r=db.execute('select completed from extra_work where course=? and account=?',(key,account)).fetchone()
    if student and not lesson_grants.available(lesson_grants.state(db,account,key),i,r[0] if r else 0):return deny()
   return disk_portal.stream(env,start,courses.source_path(key).with_name(key+'-'+str(i)+'.mp4'))
  if tail!=key:return deny()
  with p.database() as db:
   number=academic.number(db,key)
   rev=admin_settings.revision(db,account,key)
   if student:
    row=db.execute('select completed,payload from extra_work where course=? and account=?',(key,account)).fetchone()
    policy=lesson_grants.state(db,account,key)
    if not lesson_grants.any_open(policy,row[0] if row else 0,size):
     return lesson_grants.waiting(start,account,key,rev,policy,bool(row and row[0]>=size))
    if row and row[0]==size-1:
     token=finish_step.ready(json.loads(row[1]),account,key,size,rev)
     if token and lesson_grants.available(policy,size-1,size-1):
      return finish_step.material(start,account,key,size,rev,token,course['title'])
   if key==SERVER and (student or review):
    prior=snapshot or db.execute('select payload from extra_work where course=? and account=?',(key,account)).fetchone()
    if prior:rows=for_work(rows,json.loads(prior[0]))
  seed=dict(guard=guard,key=key,games=list(_game_slots(key)),exam=exam,staff=staff,review=bool(review),person=profile,title=course['title'],uid=account,rev=rev,
    titles=[r['title'] for r in rows],systems=[SYSTEMS[r['sys']] for r in rows],practice=[bool(r['task']) for r in rows])
  body=(p.ROOT/'os_lab.html').read_text().replace('__LAB__',json.dumps(seed).replace('<','\\u003c'))
  import practice_tips
  body=practice_tips.windows(body,rows,exam)
  if review:
   import review_modules
   body=body.replace('<a id="home"',review_modules.control(active,account,key)+'<a id="home"',1)
  elif staff:
   import review_modules
   body+=review_modules.personal(active,key)
  if not exam:
   body=(p.ROOT/'win_arcade.html').read_text()+body
  body+=(p.ROOT/'study-shell.html').read_text()
  return p.response(start,course_icons.numbered(p.page(course['title'],body,module=True),number),headers=[('Cache-Control','no-store'),('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; media-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),('Permissions-Policy','display-capture=()')])
 # Only a checkpoint created by 'next' can be confirmed. Never take lab
 # answers, console history or completion counts from the confirmation page.
 if method=='POST' and tail==key+'/state' and student:
  try:d=courses.data(env,4096)
  except (ValueError,TypeError):return deny()
  if not isinstance(d,dict) or d.get('account_id')!=account or not d.get('confirm_finish') or d.get('completed')!=size:return deny()
  with p.database() as db:
   db.execute('BEGIN IMMEDIATE')
   rev=admin_settings.revision(db,account,key)
   if d.get('__revision')!=rev:return deny()
   row=db.execute('select completed,payload from extra_work where course=? and account=?',(key,account)).fetchone()
   if not row or row[0]!=size-1:return deny()
   return finish_step.guard(db,start,account,key,size,rev,row[0],json.loads(row[1]),lesson_grants.state(db,account,key),d)
 if method!='POST' or tail!=key+'/lab':return deny()
 try:d=courses.data(env,150000)
 except (ValueError,TypeError):return deny()
 if not isinstance(d,dict) or d.get('uid')!=account:return deny()
 action=d.get('action');i=d.get('i')
 if type(i)!=int or not -1<=i<size or action not in ['view','begin','ping','interrupt','resume','command','restart','answer','next']:return deny()
 with p.database() as db:
  if student or action=='resume':db.execute('BEGIN IMMEDIATE')
  rev=admin_settings.revision(db,account,key)
  if rev!=d.get('rev') and student and exam and action in ('ping','interrupt','view','begin'):
   return reply(dict(reload=True))
  if rev!=d.get('rev') or student and blocked(db,account,key):return deny()
  saved=snapshot or db.execute('select payload from extra_work where course=? and account=?',(key,account)).fetchone()
  w=json.loads(saved[0]) if saved else {'completed':0}
  n=w['completed'];now=int(time.time())
  if n>size:return deny()
  policy=lesson_grants.state(db,account,key) if student else {}
  if student and finish_step.ready(w,account,key,size,rev):
   if not lesson_grants.available(policy,size-1,n):return deny('Доступ закрыт преподавателем')
   return finish_step.advance(start)
  available=[x for x in range(size) if staff or lesson_grants.available(policy,x,n)]
  student_available=None
  if review:
   student_policy=lesson_grants.state(db,account,key)
   actual=db.execute('select completed from extra_work where course=? and account=?',(key,account)).fetchone()
   student_available=[j for j in range(size) if lesson_grants.available(student_policy,j,actual[0] if actual else 0)] if course['visible'] and not student_policy.get('restricted') else []
  if not available:return deny('Доступ закрыт преподавателем')
  if i<0:i=min(n,size-1) if min(n,size-1) in available else available[0]
  if i not in available:return reply(dict(error='Урок закрыт',closed=True),'409 Conflict')
  if key==SERVER and (student or review):rows=for_work(rows,w)
  t=rows[i];logs=w.setdefault('terminal',[[] for _ in rows]);answers=w.setdefault('answers',{});idx=str(i)
  changed=False;starttime=w.get('start',0)
  if exam and student and n<size:
   if not starttime and action=='begin':
    module_timing.opened(db,account,key);starttime=w['start']=now;changed=True
   if not starttime:return reply(dict(wait=True))
   if not w.get('locked') and now>=starttime+5400:return reply(dict(expired=True,n=n))
   if guard and action=='interrupt' and not w.get('locked'):
    w['locked']=now;w.setdefault('incidents',[]).append(now);changed=True
  lock=w.get('locked') if guard else None
  locked=bool(lock)
  left=max(0,starttime+5400-(lock or now)) if exam and starttime and n<size else None
  can_resume=bool(review and exam and locked and left and not snapshot and lesson_grants.may_edit(active,db))
  if action=='resume':
   if not can_resume or d.get('lockedAt')!=lock or 'rollbackTo' not in d:return deny()
   target=d['rollbackTo']
   if target is not None and (type(target)!=int or not 1<=target<=n+1):return deny()
   first=n if target is None else target-1
   if first not in student_available or db.execute('select 1 from accounts a join student_access s on a.roster_id=s.roster where a.id=? and s.blocked=1',(account,)).fetchone():
    return deny('Сначала откройте доступ к кабинету, модулю и выбранному заданию.')
   if target is not None:
    # Archive the interrupted attempt separately, never as current student work.
    db.execute('''CREATE TABLE IF NOT EXISTS exam_rollbacks(
     account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
     course TEXT NOT NULL, revision INTEGER NOT NULL, actor TEXT NOT NULL,
     created INTEGER NOT NULL, destination INTEGER NOT NULL, payload TEXT NOT NULL)''')
    db.execute('insert into exam_rollbacks values(?,?,?,?,?,?,?)',(account,key,rev,active['login'],now,target,saved[0]))
    w['completed']=first
    w['terminal']=logs[:first]+[[] for _ in rows[first:]]
    for field in ('answers','starts'):
     w[field]={k:v for k,v in w.get(field,{}).items() if k.isdecimal() and int(k)<first}
    w.pop(finish_step.KEY,None)
    exercise_time.reset(db,account,key,first)
    w['__exercise_times']=exercise_time.read(db,account,key)
    db.execute('delete from extra_events where course=? and account=? and lesson>?',(key,account,first))
   # A stale interrupt or answer cannot change the reopened attempt.
   db.execute('insert into work_revision values(?,?,?) on conflict(account,course) do update set revision=excluded.revision',(account,key,rev+1))
   w.setdefault('original_start',starttime)
   w.update(start=now+left-5400,resumed=now,__revision=rev+1,account_id=account)
   del w['locked']
   finish_step.store(db,account,key,w,now)
   audit=dict(account=account,course=key,lockedAt=lock,completed=n,rollbackTo=target,left=left,revision=rev+1)
   db.execute('insert into command_audit(actor,action,target,created) values(?,?,?,?)',(active['login'],'exam_resume',json.dumps(audit),now))
   return reply(dict(ok=True,n=w['completed'],left=left))
  clock=dict(left=left,locked=locked,incidents=len(w.get('incidents',[])),n=n)
  if action=='ping' and exam and review and not snapshot:
   return reply(dict(**clock,studentAvailable=student_available,canResume=can_resume,lockedAt=lock if can_resume else None,i=i))
  if action in ('interrupt','ping') or student and locked:
   if changed:finish_step.store(db,account,key,w,now)
   return reply(clock)
  if student and not exam and n<size:module_timing.opened(db,account,key)
  editable=staff or (i>=n and n<size)
  if student and action not in ('view','begin') and not editable:return deny('Работа в режиме просмотра')
  order=[0,1,2];random.Random(f'{account}/{key}/{i}').shuffle(order)
  if action not in ('view','begin') and staff:
   hist=d.get('sandbox',[])
   if not isinstance(hist,list) or len(hist)>180 or any(not isinstance(x,str) or not x.strip() or len(x)>260 for x in hist):return deny()
   logs[i]=hist
   answers.pop(idx,None)
  if student and editable and t['task'] and not exam:
   began=w.setdefault('starts',{}).setdefault(idx,now)
   if action=='view' and began==now:changed=True
   remaining=max(0,began+150-now) if guard else 0
  else:remaining=0
  message=''
  if action in ('command','restart'):
   if not t['task'] or idx in answers:return deny()
   raw=d.get('line','')
   if action=='restart':logs[i]=[]
   elif not isinstance(raw,str) or not raw.strip() or len(raw)>260 or len(logs[i])>=180:return deny('Лимит журнала. Начните практику заново.')
   else:logs[i].append(raw.strip())
   changed=True
  sim=run(t,logs[i])
  if action=='answer' and idx not in answers:
   if not all(sim['steps']):message='Сначала выполните все действия в терминале.'
   elif type(d.get('pick'))!=int or d['pick']!=order.index(0):message='Ответ не принят. Проверьте результат ещё раз.'
   else:answers[idx]=d['pick'];changed=True
  if action=='next':
   # A stored answer is only issued after all emulator steps pass. The locked
   # transcript cannot be edited or repaired after an emulator update.
   if idx not in answers:return deny('Сначала пройдите проверку')
   if remaining:return deny('Минимальное время практики ещё не прошло')
   if student:
    if i!=n:return deny('Сначала завершите предыдущие уроки')
    w['completed']=n+1;changed=True
  if changed and student:
   if exam and int(time.time())>=starttime+5400:return reply(dict(expired=True,n=n))
   if action in ('command','restart','answer'):
    stamp=time.time_ns()//1000000
    db.execute('insert into exercise_times values(?,?,?,?,?) on conflict(account,course,exercise) do update set last_edit=excluded.last_edit',(account,key,idx+('-q' if action=='answer' else '-terminal'),stamp,stamp))
   w['__revision']=rev;w['account_id']=account
   w['__exercise_times']=exercise_time.read(db,account,key)
   if action=='next' and w['completed']==size:
    return finish_step.stage(db,start,account,key,size,rev,w,now)
   payload=finish_step.store(db,account,key,w,now)
   if w['completed']>n:
    db.execute('insert into extra_events(course,account,lesson,happened,payload) values(?,?,?,?,?)',(key,account,n+1,now,payload))
    return reply(dict(advance=True,n=n+1,closed=n+1<size and not lesson_grants.available(policy,n+1,n+1)))
  last=max([v['last_edit'] for name,v in w.get('__exercise_times',{}).items() if name.startswith(idx+'-')]+[0])
  slot=_game_slots(key).get(i)
  game=_missions()[slot] if slot and (staff or i<n or idx in answers) else None
  return reply(dict(**clock,game=game,i=i,serverLab=t.get('server_lab',False),available=available,studentAvailable=student_available,body=t['body'],task=t['task'],quiz=t['quiz'][0],options=[t['quiz'][j+1] for j in order],
   selected=answers.get(idx),message=message,sim=sim,history=logs[i],remaining=remaining,edited=last,editable=editable,canResume=can_resume,lockedAt=lock if can_resume else None))

