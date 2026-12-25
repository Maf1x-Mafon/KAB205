import academic
import lesson_grants
from threading import Lock
import student_faces
import hashlib,html,json,time,secrets
from pathlib import Path
from urllib.parse import parse_qs
from html.parser import HTMLParser
from functools import lru_cache
import portal as p
import student_tools
import card_design
import module_media

def is_owner(active):
 return bool(active and active['login']=='portalowner')


def password_scope(active,db):
 # Apply the same roster access check to links, searches and password changes.
 if not active:return frozenset()
 import owner_accounts
 staff=owner_accounts.profile(active['login'],db)
 if not staff or staff['disabled'] or staff['role'] not in academic.GROUP_MANAGERS:
  return frozenset()
 return frozenset(r[0] for r in db.execute('SELECT code FROM cohorts'))


def can_set_student_password(active,db=None,group=None):
 if db is None:
  with p.database() as conn:return can_set_student_password(active,conn,group)
 scope=password_scope(active,db)
 return group in scope if group is not None else bool(scope)


# A password confirmation is valid once, for this staff session and roster entry only.
_receipts={}
_receipt_lock=Lock()

def password_receipt(env,ident,consume=None):
 from http.cookies import SimpleCookie
 cookies=SimpleCookie()
 cookies.load(env.get('HTTP_COOKIE',''))
 session=cookies.get('__Host-kab205-admin')
 if not session:return False if consume is not None else ''
 now=time.monotonic()
 key=(p.digest(session.value),ident)
 with _receipt_lock:
  for k,(_,end) in list(_receipts.items()):
   if end<=now:_receipts.pop(k,None)
  if consume is not None:
   if not consume or _receipts.get(key,(None,))[0]!=consume:return False
   _receipts.pop(key)
   return True
  nonce=secrets.token_urlsafe(16)
  _receipts[key]=(nonce,now+90)
  return nonce

def password_link(roster,account,permitted):
 if not permitted or account is None:return ''
 return f'<a class="button secondary password-shortcut" href="/admin/student-settings/{int(roster)}#student-password">Сменить пароль</a>'

def revoke_student_sessions(db,account):
 db.execute('DELETE FROM sessions WHERE account_id=?',(account,))
 for table in ('disk_sessions','disk_tickets','site_returns'):
  db.execute(f"DELETE FROM {table} WHERE kind='student' AND subject=?",(str(account),))

def revoke_student_credentials(db,account,active,exclude=-1):
 revoke_student_sessions(db,account)
 db.execute("UPDATE password_requests SET status='rejected',salt=NULL,verifier=NULL,decided_by=?,decided=? WHERE account=? AND id<>? AND status IN ('pending','draft')",(active['login'],int(time.time()),account,exclude))


def setup():
 with p.database() as db:
  lesson_grants.setup(db)
  db.execute('''CREATE TABLE IF NOT EXISTS staff_lesson_marks(
   login TEXT NOT NULL REFERENCES staff_accounts(login) ON UPDATE CASCADE ON DELETE CASCADE,
   course TEXT NOT NULL,lesson INTEGER NOT NULL CHECK(lesson>=0),marked INTEGER NOT NULL,
   PRIMARY KEY(login,course,lesson))''')
  db.execute('CREATE TABLE IF NOT EXISTS course_permissions(account INTEGER,course TEXT,allowed INTEGER NOT NULL,PRIMARY KEY(account,course))')
  db.execute('CREATE TABLE IF NOT EXISTS student_access(roster INTEGER PRIMARY KEY,blocked INTEGER NOT NULL DEFAULT 0)')
  db.execute('CREATE TABLE IF NOT EXISTS lesson_overrides(account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,lesson INTEGER NOT NULL,allowed INTEGER NOT NULL,PRIMARY KEY(account,lesson))')
  db.execute('CREATE TABLE IF NOT EXISTS lesson_access(account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,course TEXT NOT NULL,through_lesson INTEGER NOT NULL,PRIMARY KEY(account,course))')
  db.execute('CREATE TABLE IF NOT EXISTS work_revision(account INTEGER,course TEXT,revision INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(account,course))')

def revision(db,account,course):
 row=db.execute('SELECT revision FROM work_revision WHERE account=? AND course=?',(account,course)).fetchone()
 return row[0] if row else 0

def lesson_access(db,account,course='python'):
 row=db.execute('SELECT through_lesson FROM lesson_access WHERE account=? AND course=?',(account,course)).fetchone()
 return row[0] if row else 0

def prepare_lesson_access(source,account,policy=None):
 if policy is None:
  with p.database() as db:policy=lesson_grants.state(db,account,'python')
 overrides=policy['lessons']
 seed='<script>window.__LESSON_ACCESS__='+json.dumps(overrides)+';</script>'
 source=source.replace('</head>',seed+'</head>',1)
 source=source.replace('  const current = requested < 0 ? lastUnlocked : Math.min(requested, lastUnlocked);',"""  const available=i=>(window.__COURSE_REVIEW__&&!window.__COURSE_COMPLETED__)||(Object.prototype.hasOwnProperty.call(window.__LESSON_ACCESS__||{},i)?window.__LESSON_ACCESS__[i]:i<=lastUnlocked);
  const regular=Math.min(completed,pages.length-1);
  const preferred=requested<0?regular:requested;
  const current=available(preferred)?preferred:available(regular)?regular:pages.findIndex((page,i)=>available(i));""")
 source=source.replace("  if (requested > lastUnlocked) {", "  if (current>=0 && current!==requested) {")
 source=source.replace("    history.replaceState(null, '', '#' + pages[current].id);","    if(current>=0)history.replaceState(null, '', '#' + pages[current].id);")
 source=source.replace('    if (i <= lastUnlocked) {','    if (available(i)) {')
 # The boundary can be completed independently. A one-off grant never
 # unlocks adjacent lessons and normal progress stays strictly sequential.
 source=source.replace('async function syncWork(requestedCompleted){','async function syncWork(requestedCompleted,rangeStep){')
 source=source.replace('work:submittedWork,account_id:', 'work:submittedWork,rangeStep,account_id:')
 source=source.replace('async complete(count) {','async complete(count,rangeStep) {')
 source=source.replace('await syncWork(count) || false','await syncWork(count,rangeStep) || false')
 source=source.replace('function showLesson() {',"""function rangeBoundary(i){
  return !courseWorkReadonly()&&!courseAdminOwn()&&i>completed&&i+1<pages.length&&
    i===Number(window.__COURSE_UNLOCKED__)&&window.__LESSON_ACCESS__[i]===true&&window.__LESSON_ACCESS__[i+1]!==false;
 }
 function showLesson() {""")
 source=source.replace('if (i !== completed) return;', 'if (i !== completed && !rangeBoundary(i)) return;')
 source=source.replace('    if (i === completed) {','    if (i === completed || rangeBoundary(i)) {')
 source=source.replace('result = await workProfile.complete(completed + 1);',
     'result = rangeBoundary(i)?await workProfile.complete(completed,i):await workProfile.complete(completed+1);')
 source=source.replace('      completed = readCompleted();',"""      if(result.openedIndex===i+1){
        history.replaceState(null,'','#'+pages[i+1].id);
        location.reload();return;
      }
      completed = readCompleted();""")
 source=source.replace('    if (i > completed) return;',"""    if(i>completed&&!rangeBoundary(i)){const n=window.__LESSON_ACCESS__[i+1]===true?i+1:completed;if(n<pages.length&&window.__LESSON_ACCESS__[n]!==false)location.hash='#'+pages[n].id;else location.href='/modules';return;}""")
 source=source.replace("      : (i < completed ? 'Следующий урок' : 'Прочитал, дальше');","      : (i < completed ? 'Следующий урок' : 'Прочитал, дальше');\n    if(!courseWorkReadonly() && !courseAdminOwn() && i>completed&&!rangeBoundary(i))action.textContent=window.__LESSON_ACCESS__[i+1]===true?'Следующий урок':window.__LESSON_ACCESS__[completed]===false?'К модулям':'К текущему уроку';\n    if(!courseAdminOwn()&&i<completed&&window.__LESSON_ACCESS__[i+1]===false&&(!window.__COURSE_REVIEW__||window.__COURSE_COMPLETED__)){action.textContent='Следующий урок закрыт';action.disabled=true;}")
 return source

def overview(start):
 import management as m
 with p.database() as db:
  roster=db.execute('SELECT r.id,r.group_code,a.id account_id FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id').fetchall()
  visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
  base=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
  courses=db.execute('SELECT id,title,lessons,visible FROM extra_courses ORDER BY rowid').fetchall()
  cmap=academic.curriculum(db);cohorts=academic.assignments(db)
  completed={r['account_id']:set() for r in roster if r['account_id']}
  for row in db.execute('SELECT account_id FROM progress WHERE completed>=?',(m.total(),)):
   if row[0] in completed:completed[row[0]].add('python')
  for row in db.execute('SELECT w.account,w.course FROM extra_work w JOIN extra_courses c ON c.id=w.course WHERE w.completed>=c.lessons'):
   if row[0] in completed:completed[row[0]].add(row[1])
 titles=[('python',base,visible)]+[(c['id'],c['title'],c['visible']) for c in courses]
 staff='<a class="settings-destination" href="/admin/staff"><span>03</span><h2>Управление администраторами, преподавателями и внештатными аккаунтами</h2></a>' if is_owner(m.ADMIN_CONTEXT.get()) else ''
 import appearance
 current=m.ADMIN_CONTEXT.get()
 season_link='<a class="button" href="/account-ui/appearance"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M3.5 10 7.7 9 6.5 5m11 14-1.2-4 4.2-1M3.5 14l4.2 1-1.2 4m11-14-1.2 4 4.2 1"/></svg> Внешний вид</a>' if current and appearance.permitted(('staff',current['login'])) else ''
 out=m.navbar()+'<main class="catalog"><p class="eyebrow">ПОРТАЛ ПРЕПОДАВАТЕЛЯ</p><div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:24px"><h1 style="margin:0">Управление</h1>'+season_link+'</div><div class="settings-destinations"><a class="settings-destination" href="/admin/modules"><span>01</span><h2>Настройки модулей</h2><p>Модули, видимость и аналитика</p></a><a class="settings-destination" href="/admin/students"><span>02</span><h2>Управление учениками</h2><p>Группы, доступ и управление прогрессом</p></a>' +staff+academic.tools(current)+('<a class="settings-destination" href="/admin/attendance"><span><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M8 15l3 3 5-5"/></svg></span><h2>Посещаемость</h2><p>Журнал по группам и автоучёт на время пары</p></a>' if academic.role(current) in ('owner','admin','teacher') else '')+'</div><h2>Сводка по группам</h2><div class="group-overviews">'
 for group in p.GROUPS:
  current_titles=[x for x in titles if x[0] in cmap[group]]
  people=[r for r in roster if r['group_code']==group];registered=sum(bool(r['account_id']) for r in people)
  out+=f'<article class="group-overview"><header><h3>{group}</h3><span>{cohorts[group]["track"]} · {cohorts[group]["year"]} курс</span><br><span>{len(people)} студентов · {registered} аутентифицированы</span></header>'
  registered_people=[r for r in people if r['account_id']]
  if registered_people:
   out+='<div class="group-avatar-stack">'+''.join(student_faces.face(r['account_id']) for r in registered_people[:4])+('<small>+'+str(len(registered_people)-4)+'</small>' if len(registered_people)>4 else '')+'</div>'
  for ident,title,published in current_titles:
   count=sum(ident in completed.get(r['account_id'],set()) for r in people)
   out+=f'<div class="group-course-line"><strong>{html.escape(title)}</strong>{'<span class="module-hidden-label">Скрыт от студентов</span>' if not published else ''}<span>Завершили {count} из {len(people)} студентов</span><progress max="{max(len(people),1)}" value="{count}"></progress></div>'
  if not current_titles:out+='<p>Доступных студентам модулей пока нет.</p>'
  out+=f'<a class="button group-open-button" href="/admin/groups/{group}">Открыть группу <span aria-hidden="true">→</span></a></article>'
 return p.response(start,p.page('Управление',out+'</div></main>'))

def module_settings(start):
 import management as m,courses
 with p.database() as db:
  meta=db.execute('SELECT * FROM module_meta WHERE id=1').fetchone();visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
 out=m.navbar()+f'<main class="catalog"><header class="module-section-header"><h1>Настройки модулей</h1><a class="button add-module-action" href="/admin/courses/new">＋ Добавить модуль</a></header><div class="admin-module-grid"><a class="module module-settings-card" href="/admin/module?view=settings" aria-label="Настройка модуля Базовый Python">{card_design.cover("python",meta["title"],1)}<div class="module-body"><p class="eyebrow">{academic.module_label()}Модуль 1 · {m.total()} уроков</p><h2>{html.escape(meta["title"])}</h2><p>{html.escape(meta["description"])}</p><p class="module-visibility {'is-open' if visible else 'is-hidden'}"><span aria-hidden="true"></span>{"Открыт студентам" if visible else "Скрыт от студентов"}</p></div></a>'+courses.cards(True,settings_cards=True)+'</div></main>'
 return p.response(start,p.page('Настройки модулей',out))

def add_student(start,error=''):
 import management as m
 options=''.join('<option>'+g+'</option>' for g in p.GROUPS)
 out=m.navbar()+'<main class="catalog"><a href="/admin/students">← Управление учениками</a><h1>Добавить студента</h1><p role="status">'+html.escape(error)+'</p><form method="post" class="add-student-form"><label>Фамилия и имя<input name="name" required maxlength="160" autocomplete="off"></label><label>Группа<select name="group">'+options+'</select></label><button>Добавить студента</button></form></main>'
 return p.response(start,p.page('Добавить студента',out))

def lesson_keys():
 class Parser(HTMLParser):
  def __init__(self):super().__init__();self.lesson=-1;self.answer=0;self.mapping={}
  def handle_starttag(self,tag,attrs):
   a=dict(attrs);classes=a.get('class','').split()
   if tag=='section' and 'lesson-page' in classes:
    try:self.lesson=int(a.get('id','').removeprefix('lesson-'))
    except ValueError:pass
   row=self.mapping.setdefault(self.lesson,{'answers':[],'editors':[]})
   if 'self-check' in classes or 'offline-quiz' in classes:row['answers'].append(str(self.answer));self.answer+=1
   if 'practice-editor' in classes and a.get('data-editor-key'):row['editors'].append(a['data-editor-key'])
 parser=Parser();parser.feed(p.MODULE_PATH.read_text());return parser.mapping

def lesson_evidence():
 """Read canonical quiz keys/controls, using the same document order as workProfile."""
 path=p.MODULE_PATH;stat=path.stat()
 return _lesson_evidence(str(path),stat.st_mtime_ns,stat.st_size)

@lru_cache(maxsize=4)
def _lesson_evidence(path,mtime,size):
 class Parser(HTMLParser):
  def __init__(self):
   super().__init__();self.lesson=-1;self.index=0;self.depth=0;self.quiz=None;self.mapping={}
  def handle_starttag(self,tag,attrs):
   a=dict(attrs);classes=a.get('class','').split()
   if tag=='section' and 'lesson-page' in classes:self.lesson=int(a['id'].removeprefix('lesson-'))
   row=self.mapping.setdefault(self.lesson,{'quizzes':[],'editors':[]})
   if 'self-check' in classes or 'offline-quiz' in classes:
    self.quiz={'id':str(self.index),'kind':a.get('data-kind','offline'),'key':a.get('data-key',''),'controls':[],'depth':self.depth}
    self.index+=1;row['quizzes'].append(self.quiz)
   if self.quiz and tag in ('input','select'):self.quiz['controls'].append(a)
   if 'practice-editor' in classes and a.get('data-editor-key'):row['editors'].append(a['data-editor-key'])
   if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.depth+=1
  def handle_endtag(self,tag):
   if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):
    self.depth-=1
    if self.quiz and self.depth==self.quiz['depth']:self.quiz=None
  def handle_startendtag(self,tag,attrs):
   self.handle_starttag(tag,attrs)
   if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.handle_endtag(tag)
 parser=Parser();parser.feed(module_media.source_text(Path(path)));return parser.mapping

def quiz_correct(quiz,answers):
 """Validate saved control values, not browser-supplied success flags."""
 controls=quiz['controls']
 if not isinstance(answers,list) or len(answers)!=len(controls) or not controls:return False
 chosen=[]
 for control,value in zip(controls,answers):
  if control.get('type') in ('radio','checkbox'):
   if type(value) is not bool:return False
   if value:chosen.append(control.get('value','on'))
  elif not isinstance(value,str) or not value.strip():return False
 kind=quiz['kind']
 if kind=='offline':return ','.join(chosen)==quiz['key']
 try:
  key=json.loads(quiz['key'])
  if kind=='choice':return [int(value) for value in chosen]==key
  if kind=='text':
   def normalize(value):return ' '.join(value.strip().lower().replace('ё','е').split())
   return all(any(normalize(value)==normalize(expected) for expected in key) for value in answers)
  return len(answers)==len(key) and all(str(expected)==value for expected,value in zip(key,answers)) and (kind!='order' or len(set(answers))==len(answers))
 except (ValueError,TypeError):return False

def completion_evidence(db,account,work,first,last):
 """Require canonical quizzes and server-checked code for each newly completed lesson."""
 if not isinstance(work,dict):return False
 mapping=lesson_evidence();owner='student:'+str(account)
 for index in range(first,last):
  row=mapping.get(index)
  if row is None:return False
  for quiz in row['quizzes']:
   if not quiz_correct(quiz,work.get('answers',{}).get(quiz['id'])):return False
  for key in row['editors']:
   code=work.get('solutions',{}).get(key)
   if not isinstance(code,str) or not code.strip():return False
   try:code_hash=hashlib.sha256(code.encode('utf-8')).hexdigest()
   except UnicodeEncodeError:return False
   checked=db.execute('SELECT passed,passed_code_hash FROM exercise_checks WHERE owner=? AND exercise=? AND account=?',(owner,key,account)).fetchone()
   if not checked or not checked['passed'] or checked['passed_code_hash']!=code_hash:return False
 return True

def reset_work(db,account,course,from_lesson=None):
 import exercise_time
 exercise_time.reset(db,account,course,from_lesson if course=='python' else None)
 rev=revision(db,account,course)+1
 db.execute('INSERT INTO work_revision VALUES(?,?,?) ON CONFLICT(account,course) DO UPDATE SET revision=excluded.revision',(account,course,rev))
 if course=='python':
  import python_checks,management
  python_checks.reset(db,account,0 if from_lesson is None else from_lesson,management.total()-1)
  if from_lesson is None:
   db.execute('DELETE FROM progress WHERE account_id=?',(account,));db.execute('DELETE FROM student_work WHERE account_id=?',(account,));db.execute('DELETE FROM learning_events WHERE account_id=?',(account,))
  else:
   saved=db.execute('SELECT payload FROM student_work WHERE account_id=?',(account,)).fetchone();progress=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
   work=json.loads(saved[0]) if saved else {'completed':progress[0] if progress else 0,'answers':{},'drafts':{},'solutions':{}}
   count=min(work.get('completed',0),from_lesson);work['completed']=count;work['__revision']=rev
   for index,keys in lesson_keys().items():
    if index<from_lesson:continue
    for key in keys['answers']:work.get('answers',{}).pop(key,None)
    for section in ('drafts','solutions'):
     for key in keys['editors']:work.get(section,{}).pop(key,None)
   db.execute('INSERT INTO progress VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET completed=excluded.completed,updated=excluded.updated',(account,count,int(time.time())))
   db.execute('INSERT INTO student_work VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated',(account,json.dumps(work),int(time.time())))
   db.execute('DELETE FROM learning_events WHERE account_id=? AND lesson>=?',(account,from_lesson+1))
 else:
  db.execute('DELETE FROM extra_work WHERE course=? AND account=?',(course,account))
  db.execute('DELETE FROM extra_events WHERE course=? AND account=?',(course,account))

def student_password_list(start,active):
 import management as m
 with p.database() as db:
  scope=password_scope(active,db)
  rows=db.execute("SELECT r.id,r.group_code,r.name,a.email,a.id account_id FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id ORDER BY r.group_code,r.search_name,r.id").fetchall()
 groups={}
 for student in rows:
  if student['group_code'] in scope:groups.setdefault(student['group_code'],[]).append(student)
 out=m.navbar()+"""<main class="catalog pwd-directory"><a href="/admin">← Управление</a>
 <h1>Смена пароля студента</h1>
 <p>Выберите студента, чтобы установить новый пароль без заявки. Для смены пароля нужна зарегистрированная учётная запись.</p>
 <style>
 .pwd-directory .pwd-filter{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}
 .pwd-directory .pwd-filter :is(input,select){min-height:44px;width:100%;min-width:0}
 .pwd-directory .pwd-filter label{min-width:0;display:grid;gap:6px}
 .pwd-directory .pwd-item{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-top:1px solid #988c7c40;padding:14px 0}
 .pwd-directory .pwd-item>div{min-width:0;overflow-wrap:anywhere;flex:1 1 270px}
 .pwd-directory .pwd-item small{display:block;font-size:.9em;margin-top:3px}
 .pwd-directory .pwd-item .button{min-height:44px}
 .pwd-directory details summary{cursor:pointer;min-height:44px;padding-block:10px;font-weight:650}
 .pwd-directory details[hidden],.pwd-directory .pwd-item[hidden]{display:none!important}
 @media(max-width:540px){.pwd-directory .pwd-item .button{width:100%;text-align:center}.pwd-directory .pwd-item{gap:7px}}
 </style>
 <div class="pwd-filter"><label>Поиск студента<input type="search" id="pwd-search" placeholder="Фамилия, имя или почта" autocomplete="off"></label>
 <label>Группа<select id="pwd-group"><option value="">Все группы</option>"""
 out+=''.join('<option>'+html.escape(g)+'</option>' for g in groups)
 out+='</select></label></div><p id="pwd-count" role="status"></p>'
 for group,people in groups.items():
  g=html.escape(group,quote=True)
  out+=f'<details class="profile-card" data-cohort="{g}"><summary>{g} · <span>{len(people)}</span></summary>'
  for row in people:
   action=(f'<a class="button" href="/admin/student-settings/{row["id"]}#student-password">Сменить пароль</a>' if row['account_id'] is not None else '<span>После регистрации</span>')
   out+=f'<div class="pwd-item"><div><strong>{html.escape(row["name"])}</strong><small>{html.escape(row["email"] or "")}</small></div>{action}</div>'
  out+='</details>'
 out+=r"""</main><script>
 (()=>{
  const text=document.querySelector('#pwd-search'),group=document.querySelector('#pwd-group');
  const norm=s=>s.toLocaleLowerCase('ru').replaceAll('ё','е');
  function filter(){
   const terms=norm(text.value.trim()).split(/\s+/).filter(Boolean);
   let count=0;
   for(const box of document.querySelectorAll('.pwd-directory [data-cohort]')){
    let total=0;
    for(const item of box.querySelectorAll('.pwd-item')){
     const words=norm(item.firstElementChild.textContent+' '+box.dataset.cohort);
     item.hidden=!!(group.value&&group.value!==box.dataset.cohort)||!terms.every(t=>words.includes(t));
     if(!item.hidden)total++;
    }
    const size=box.querySelectorAll('.pwd-item').length;
    box.querySelector('summary span').textContent=total===size?String(size):total+' из '+size;
    box.hidden=!total;box.open=!!(total&&(terms.length||group.value));count+=total;
   }
   document.querySelector('#pwd-count').textContent=count?'Найдено студентов · '+count:'Студенты не найдены';
  }
  text.oninput=group.onchange=filter;filter();
 })();
 </script>"""
 return p.response(start,p.page('Смена пароля студента',out))


def person(start,ident,error='',view='access',active=None,changed=False,selected=''):
 import management as m
 with p.database() as db:
  row=db.execute('SELECT r.*,a.id account_id,coalesce(sa.blocked,0) blocked FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id LEFT JOIN student_access sa ON sa.roster=r.id WHERE r.id=?',(ident,)).fetchone()
  courses=db.execute('SELECT id,title FROM extra_courses').fetchall()
  mine=academic.curriculum(db).get(row['group_code'],set()) if row else set()
  courses=[x for x in courses if x['id'] in mine]

 if not row:return p.response(start,'Студент не найден','404 Not Found')

 out=m.navbar()+f'<main class="catalog"><a href="/admin/students">← Управление учениками</a><h1>{html.escape(row["name"])}</h1><p>{row["group_code"]}</p><section class="profile-card"><h2>Доступ к порталу</h2><p>{"Заблокирован" if row["blocked"] else "Открыт"}</p><form method="post" onsubmit="return confirm(&quot;Изменить доступ студента?&quot;)"><input type="hidden" name="action" value="access"><button name="blocked" value="{int(not row["blocked"])}">{"Открыть доступ" if row["blocked"] else "Заблокировать доступ"}</button></form></section>'
 if row['account_id']:
  if can_set_student_password(active,group=row['group_code']):
   action='owner_password' if is_owner(active) else 'student_password'
   out+=f"""<style>
   #student-password{{scroll-margin-top:110px;overflow-wrap:anywhere}}
   #student-password form{{display:grid;gap:8px;max-width:560px}}
   #student-password form label{{margin:6px 0 0!important}}
   #student-password form .secret{{margin:0 0 6px!important}}
   #student-password>a{{max-width:560px;min-height:44px}}
   #student-password [role=status]:empty{{display:none}}
   #student-password [role=status]:not(:empty){{padding:12px 14px;border:1px solid #c06d50;border-radius:10px;background:#d96e4a14}}
   #student-password [role=status].pwd-ok{{border-color:#309669;background:#3096691a}}
   #student-password .secret{{display:flex;min-width:0;gap:8px;align-items:stretch}}
   #student-password .secret input{{min-width:0;flex:1;width:0;min-height:44px;font-size:16px}}
   #student-password .secret button{{width:auto;min-width:0;min-height:44px;padding-inline:12px}}
   #student-password button[type=submit]{{white-space:normal;min-height:46px;margin:6px 0}}
   @media(max-width:600px){{#student-password{{scroll-margin-top:10px}}}}
   </style><section class="profile-card" id="student-password">
   <h2>Сменить пароль студента</h2>
   <p><strong>{html.escape(row["name"])}</strong> · <span style="display:inline-block">{html.escape(row["group_code"])}</span></p>
   <p>Новый пароль действует сразу. Все сеансы студента завершатся, заявки на восстановление будут отменены. Работы и прогресс сохранятся.</p>
   <p role="status" class="{'pwd-ok' if changed else ''}">{'Пароль изменён. Все прежние сеансы завершены.' if changed else html.escape(error)}</p>
   <form method="post" action="/admin/student-settings/{ident}#student-password">
    <input type="hidden" name="action" value="{action}">
    <input type="hidden" name="account" value="{row['account_id']}">
    <label>Новый пароль<input type="password" name="password" autocomplete="new-password" required maxlength="256"></label>
    <label>Повторите пароль<input type="password" name="repeat" autocomplete="new-password" required maxlength="256"></label>
    <button type="submit">Сменить пароль сразу</button>
   </form><a href="/admin/students?view=password">Перейти к списку студентов</a>
   </section>"""+p.password_tools
   if changed:out+='<script>history.replaceState(null,"",location.pathname+"#student-password")</script>'
  if is_owner(active):
   out+='<section class="profile-card"><h2>Действия владельца</h2><p>Отключение закрывает доступ к порталу и завершает все сеансы. Работы и прогресс сохраняются.</p><form method="post" onsubmit="return confirm(&quot;Отключить ученика и завершить все сеансы?&quot;)"><input type="hidden" name="action" value="owner_disable"><button>Отключить ученика</button></form></section>'
  out+=lesson_grants.panel(ident,row['account_id'],selected)
  if mine:out+=student_tools.controls(courses,'python' in mine)
 else:
  out+='<section class="profile-card"><h2>Ожидает регистрации</h2><p>Студент добавлен в список группы. Смена пароля, управление уроками и проверка работы станут доступны после регистрации.</p></section>'
 import student_desk
 return p.response(start,p.page('Доступ студента',student_desk.render(out+'</main>')))


def route(env,start,active):
 path=env['PATH_INFO'];method=env['REQUEST_METHOD']
 if path not in ('/admin/modules','/admin/students','/admin/students/add') and not path.startswith('/admin/student-settings/'):return None
 if not active:return p.redirect(start,'/login') if method=='GET' else p.response(start,'','403 Forbidden')
 import management as m,courses
 if method=='GET':
  params=parse_qs(env.get('QUERY_STRING',''))
  if path=='/admin/students' and params.get('view')==['password']:
   if not can_set_student_password(active):return p.response(start,'Доступ запрещён','403 Forbidden')
   return student_password_list(start,active)
  if path=='/admin/students':return m.student_settings(start)
  if path=='/admin/modules':return module_settings(start)
  if path=='/admin/students/add':return add_student(start)
  ident=path.removeprefix('/admin/student-settings/')
  if params.get('view')==['review-modules']:
   student=params.get('account',[''])[0]
   if not (ident.isdecimal() and student.isdecimal() and len(ident)<=18 and len(student)<=18):
    return p.response(start,'','400 Bad Request')
   import review_modules
   return review_modules.overview(start,active,int(ident),int(student),params.get('course',[''])[0])
  return person(start,int(ident),changed=password_receipt(env,int(ident),params.get('notice',[''])[0]),active=active,selected=params.get('course',[''])[0]) if ident.isdecimal() and len(ident)<=18 else p.response(start,'','404 Not Found')
 if method!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
 if path=='/admin/students':
  e=dict(env,PATH_INFO='/admin')
  # Existing student update and delete handlers remain authoritative.
  return m.core_application_students_post(e,start)
 try:
  d=courses.data(env,4096)
  if d.get('action') in ('student_password','owner_password','owner_disable') and not path.startswith('/admin/student-settings/'):return p.response(start,'','403 Forbidden')
  if d.get('action') in ('owner_password','owner_disable') and not is_owner(active):return p.response(start,'','403 Forbidden')
  with p.database() as db:
   if path=='/admin/modules':
    if d.get('action')=='staff_lesson_mark':
     import review_modules
     db.execute('BEGIN IMMEDIATE')
     try:result=review_modules.mark_personal(db,active,d)
     except PermissionError:
      db.rollback()
      return p.response(start,'Доступ запрещён','403 Forbidden')
     except (TypeError,ValueError):
      db.rollback()
      return p.response(start,'Проверьте урок.','409 Conflict')
     return p.response(start,json.dumps(result),content_type='application/json',headers=[('Cache-Control','private, no-store')])
    if d.get('visible') not in ('0','1'):raise ValueError()
    db.execute('UPDATE module_settings SET visible=? WHERE id=1',(int(d['visible']),))
   elif path=='/admin/students/add':
    name=d.get('name','').strip();group=d.get('group','')
    if not name or len(name)>160 or group not in p.GROUPS:raise ValueError()
    db.execute('INSERT INTO roster(group_code,name,search_name) VALUES(?,?,?)',(group,name,p.normalized(name)))
   else:
    ident=int(path.removeprefix('/admin/student-settings/'));db.execute('BEGIN IMMEDIATE')
    row=db.execute('SELECT r.id,r.group_code,a.id account FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id WHERE r.id=?',(ident,)).fetchone()
    if not row:raise ValueError()
    if d.get('action')=='lesson_credit':
     import review_modules
     try:result=review_modules.credit(db,active,row,d)
     except PermissionError:
      db.rollback()
      return p.response(start,'Доступ запрещён','403 Forbidden')
     except (ValueError,TypeError):
      db.rollback()
      return p.response(start,'Прогресс или доступ изменился. Обновите список.','409 Conflict')
     return p.response(start,json.dumps(result),content_type='application/json',headers=[('Cache-Control','private, no-store')])
    if d.get('action') in ('lesson_toggle','lesson_auto','lesson_access','lesson_access_close','module_unlock','module_auto'):
     try:policy=lesson_grants.change(db,active,row['account'],d)
     except PermissionError:return p.response(start,'Доступ запрещён','403 Forbidden')
     except (ValueError,TypeError):return p.response(start,'Проверьте модуль и группу студента.','409 Conflict')
     return p.response(start,json.dumps(policy),content_type='application/json')
    if row['account'] and d.get('action') in ('reset_selection','reset_course','reset_lessons'):
     if d.get('course','python') not in academic.account_modules(db,row['account']):raise ValueError()
    if d.get('action') in ('student_password','owner_password'):
     if not can_set_student_password(active,db,row['group_code']):return p.response(start,'','403 Forbidden')
     if not row['account'] or d.get('account')!=str(row['account']):
      return p.response(start,'Запись студента изменилась. Откройте карточку заново.','409 Conflict')
     password=d.get('password','');repeat=d.get('repeat','')
     error=p.new_password_error(password,repeat)
     if len(password)>256 or len(repeat)>256:error='Пароль слишком длинный.'
     if error:
      db.rollback()
      return person(start,ident,error=error,active=active)
     salt=secrets.token_bytes(16)
     db.execute('UPDATE accounts SET salt=?,password_hash=? WHERE id=?',(salt,p.password_hash(password,salt),row['account']))
     revoke_student_credentials(db,row['account'],active)
     db.execute("INSERT INTO command_audit(actor,action,target,created) VALUES(?,?,?,?)",(active['login'],'student_password',json.dumps({'account':row['account']}),int(time.time())))
    elif d.get('action')=='owner_disable':
     db.execute('INSERT INTO student_access VALUES(?,1) ON CONFLICT(roster) DO UPDATE SET blocked=1',(ident,))
     if row['account']:revoke_student_credentials(db,row['account'],active)
    elif d.get('action')=='access':
     blocked=int(d.get('blocked','-1'))
     if blocked not in (0,1):raise ValueError()
     db.execute('INSERT INTO student_access VALUES(?,?) ON CONFLICT(roster) DO UPDATE SET blocked=excluded.blocked',(ident,blocked))
     if blocked and row['account']:revoke_student_sessions(db,row['account'])
    elif d.get('action')=='course_access' and row['account']:
      return p.response(start,'Модули открываются только после завершения предыдущих.','403 Forbidden')

    elif d.get('action')=='reset_selection' and row['account']:
     course=d.get('course','')
     if course!='python' and not db.execute('SELECT 1 FROM extra_courses WHERE id=?',(course,)).fetchone():raise ValueError()
     if d.get('reset_mode')=='all':reset_work(db,row['account'],course)
     elif d.get('reset_mode')=='range':student_tools.reset(db,row['account'],course,int(d.get('first','-1')),int(d.get('last','-1')))
     else:raise ValueError()
    elif d.get('action')=='reset_course' and row['account']:
     course=d.get('course','')
     if course!='python' and not db.execute('SELECT 1 FROM extra_courses WHERE id=?',(course,)).fetchone():raise ValueError()
     reset_work(db,row['account'],course)
    elif d.get('action')=='reset_lessons' and row['account']:
     index=int(d.get('lesson','-1'))
     if not 0<=index<m.total():raise ValueError()
     reset_work(db,row['account'],'python',index)
    else:raise ValueError()
    if d.get('action') in ('reset_selection','reset_course','reset_lessons') and row['account']:
     import communications
     course=d.get('course','python') if d.get('action')!='reset_lessons' else 'python'
     first=int(d.get('first','0')) if d.get('reset_mode')=='range' else int(d.get('lesson','0')) if d.get('action')=='reset_lessons' else None
     reason=d.get('reason','').strip()
     if len(reason)>1000:raise ValueError()
     communications.reset_notice(db,row['account'],active,course,first,reason)
  if d.get('action') in ('student_password','owner_password') and path.startswith('/admin/student-settings/'):
   return p.redirect(start,path+'?notice='+password_receipt(env,ident)+'#student-password')
  return p.redirect(start,'/admin/students' if path=='/admin/students/add' else path)
 except Exception:
  return add_student(start,'Проверьте данные: возможно, такой студент уже есть.') if path=='/admin/students/add' else p.response(start,'Не удалось применить действие. Проверьте данные.','400 Bad Request')
