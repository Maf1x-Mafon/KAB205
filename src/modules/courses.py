import os_lab
import finish_step
import academic
import student_faces
import module_media
import card_design
import html,json,re,time,secrets,io,csv
from pathlib import Path
from urllib.parse import parse_qs,urlencode
import portal as p
import admin_settings
import lesson_grants
import module_timing
import module_completion
import student_tools
from lesson_titles import lesson_titles,title_at

def setup():
 with p.database() as db:
  db.executescript("""
  CREATE TABLE IF NOT EXISTS course_plans(course TEXT PRIMARY KEY, content TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS course_revisions(id INTEGER PRIMARY KEY, course TEXT,editor TEXT,content TEXT,created INTEGER DEFAULT(unixepoch()));
  CREATE TABLE IF NOT EXISTS extra_courses(id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,visible INTEGER NOT NULL,lessons INTEGER NOT NULL);
  CREATE TABLE IF NOT EXISTS extra_work(course TEXT,account INTEGER,payload TEXT NOT NULL,completed INTEGER NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(course,account));
  CREATE TABLE IF NOT EXISTS extra_events(id INTEGER PRIMARY KEY,course TEXT,account INTEGER,lesson INTEGER,happened INTEGER,payload TEXT);
  """)

def detected_lessons(source):
 return len(lesson_titles(source)) or 1


def prerequisite(account,course):
 with p.database() as db:return prerequisite_in(db,account,course)

def prerequisite_in(db,account,course):
 reason=required_before(db,account,course)
 if course in os_lab.IDS:return reason
 if reason and course in lesson_grants.published(db,account):
  policy=lesson_grants.state(db,account,course)
  if any(policy['lessons'].values()):return None
 return reason

def required_before(db,account,course):
 """An exception grants specific lessons only, never automatic credit."""
 import management as m
 mine=academic.account_modules(db,account)
 if course not in mine:return 'Модуль недоступен'
 if course=='python':return None
 if course in os_lab.IDS:return os_lab.blocked(db,account,course)
 if lesson_grants.forced(db,account,course):return None
 mine.intersection_update(academic.sequence(db,course))
 current=db.execute('SELECT rowid FROM extra_courses WHERE id=?',(course,)).fetchone()
 if not current:return 'Модуль не найден'
 base_visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
 if base_visible and 'python' in mine:
  done=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
  if not done or done[0]<m.total():
   return db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
 previous=db.execute('SELECT id,title,lessons FROM extra_courses WHERE visible=1 AND rowid<? ORDER BY rowid',(current[0],)).fetchall()
 for row in previous:
  if row['id'] not in mine:continue
  done=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(row['id'],account)).fetchone()
  if not done or done[0]<row['lessons']:return row['title']
 return None

def previous_progress(account,ident):
 import management as m
 with p.database() as db:
  current=db.execute('SELECT rowid FROM extra_courses WHERE id=?',(ident,)).fetchone()
  if not current:return ''
  modules=[]
  mine=academic.account_modules(db,account).intersection(academic.sequence(db,ident))
  if 'python' in mine and db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:
   title=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
   row=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
   modules.append((title,m.total(),row[0] if row else 0))
  for row in db.execute('SELECT c.id,title,lessons,coalesce((SELECT completed FROM extra_work w WHERE w.course=c.id AND w.account=?),0) done FROM extra_courses c WHERE visible=1 AND rowid<? ORDER BY rowid',(account,current[0])):
   if row['id'] not in mine:continue
   modules.append((row['title'],row['lessons'],row['done']))
 out='<section class="previous-module-progress" aria-label="Прогресс предыдущих модулей"><p>Предыдущие модули</p>' if modules else ''
 for title,total,done in modules:
  done=max(0,min(done,total));percent=round(done*100/total) if total else 0
  out+='<div><span>'+html.escape(title)+'</span><progress max="100" value="'+str(percent)+'" aria-label="'+html.escape(title,quote=True)+'"></progress><small>'+str(done)+' из '+str(total)+' уроков · '+str(percent)+'%</small></div>'
 return out+'</section>' if modules else ''

def cards(administrator=False,account=None,show_settings=True,settings_cards=False,scope=None):
 with p.database() as db:
  rows=db.execute('SELECT rowid AS ordinal,* FROM extra_courses ORDER BY rowid ASC').fetchall()
  linked=academic.mapping(db)
  mine=None if administrator else academic.account_modules(db,account)
  base_visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
  numbered={}
  for k,sub in linked.items():
   if k=='python' and (administrator or base_visible):numbered[sub['id']]=1
 out=''
 for r in rows:
  if scope is not None and r['id'] not in scope:continue
  if not administrator and (not r['visible'] or r['id'] not in mine):continue
  sub=linked.get(r['id'])
  if not sub:continue
  number=numbered[sub['id']]=numbered.get(sub['id'],0)+1
  label=academic.module_label(sub)
  locked=prerequisite(account,r['id']) if not administrator else None
  progress='';pending=False
  if account:
   with p.database() as db:
    w=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(r["id"],account)).fetchone()
    count=w[0] if w else 0
    pending=finish_step.pending_card(db,account,r['id'],r['lessons'],count)
   percent=100 if pending else round(count*100/r["lessons"])
   status='Уроки пройдены · осталось подтвердить завершение' if pending else f'{count} из {r["lessons"]} уроков · {percent}%' 
   progress=f'<div class="module-progress"><progress max="100" value="{percent}"></progress><span>{status}</span></div>'
  card_start=f'<a class="module module-settings-card" href="/admin/courses/{r["id"]}?view=settings" aria-label="Настройка модуля {html.escape(r["title"],quote=True)}">' if administrator and settings_cards else '<article class="module">'
  cover=card_design.cover(r["id"],r["title"],number,gear=administrator and not settings_cards)
  if r['id']==academic.LINUX:cover=cover.replace('data-generated=', 'data-subject-art="linux" data-generated=',1)
  elif r['id'] in os_lab.IDS:
   subject_art={os_lab.DESKTOP:"workstation",os_lab.SERVER:"server",os_lab.EXAM:"assessment"}[r["id"]]
   cover=cover.replace('data-generated=',f'data-subject-art="{subject_art}" data-generated=',1)
  elif sub['id']!=1:cover=cover.replace('data-generated=', 'data-subject-art="generic" data-generated=',1)
  out+=card_start+f'{cover}<div class="module-body"><p class="eyebrow">{label}Модуль {number} · {r["lessons"]} уроков</p><h2>{html.escape(r["title"])}</h2><p>{html.escape(r["description"])}</p>{progress}'
  if administrator and settings_cards:
   out+='<p class="module-visibility '+('is-open' if r['visible'] else 'is-hidden')+'"><span aria-hidden="true"></span>'+('Открыт студентам' if r['visible'] else 'Скрыт от студентов')+'</p></div></a>'
   continue
  
  if administrator:out+='<p class="module-visibility '+('is-open' if r['visible'] else 'is-hidden')+'"><span aria-hidden="true"></span>'+('Открыт студентам' if r['visible'] else 'Скрыт от студентов')+'</p>'
  if account and not administrator:out+=previous_progress(account,r['id'])
  if locked:out+=f'<p class="course-lock-reason"><span class="course-lock-icon" aria-hidden="true"></span>Откроется после завершения модуля «{html.escape(locked)}»</p><button disabled>Модуль пока закрыт</button>'
  else:out+=f'<div class="module-card-actions"><a class="button" href="/modules/custom/{r["id"]}">Открыть модуль</a>' if administrator else f'<a class="button" href="/modules/custom/{r["id"]}">{"Перейти к итогам" if pending else "Открыть модуль"}</a>' 
  if administrator:
   if show_settings:out+=f'<a class="button secondary" href="/admin/courses/{r["id"]}?view=settings">Настройка модуля</a>'
   out+=f'<a class="button secondary" href="/admin/courses/{r["id"]}">Аналитика</a></div>'
  out+='</div></article>'
 return out

def message(start,text,status='400 Bad Request'):
 return p.response(start,p.page('Модуль','<main class="catalog"><h1>'+html.escape(text)+'</h1><a href="/modules">К модулям</a></main>', placeholder=True),status)

def data(env,limit=28_000_000):
 n=int(env.get('CONTENT_LENGTH','0'))
 if not 0<n<=limit:raise ValueError()
 raw=env['wsgi.input'].read(n)
 return json.loads(raw) if env.get('CONTENT_TYPE','').startswith('application/json') else {k:v[0] for k,v in parse_qs(raw.decode()).items()}

def source_path(course):
 return p.ROOT/'private'/'courses'/(course+'.html')

def dispatch(env,start,active):
 path=env['PATH_INFO'];method=env['REQUEST_METHOD']
 if not (path.startswith('/admin/courses/') or path.startswith('/modules/custom/')):return None
 import management as m
 if path.startswith('/admin/') and not active:return p.redirect(start,'/login')
 who=m.student(env)
 if not who and not active:return p.redirect(start,'/login')
 if method=='POST' and env.get('HTTP_ORIGIN')!=p.ORIGIN:return message(start,'Откройте страницу заново','403 Forbidden')
 if path=='/admin/courses/python/editor':
  import course_editor
  return course_editor.handle(env,start,'python',p.MODULE_PATH,active)
 if path=='/admin/courses/describe':
  if not active:return p.redirect(start,'/login')
  if method!='POST':return message(start,'Недопустимый запрос','405 Method Not Allowed')
  try:
   d=data(env);title=d.get('title','').strip()
   if not title or len(title)>120:raise ValueError()
   return p.response(start,json.dumps({'description':student_tools.description(title,d.get('html',''))},ensure_ascii=False),content_type='application/json')
  except (ValueError,TypeError):return message(start,'Введите название модуля')
 if path=='/admin/courses/new':
  if academic.role(active) not in academic.GROUP_MANAGERS:return message(start,'Недостаточно прав','403 Forbidden')
  if method=='GET':
   body=m.navbar()+'''<main class="catalog"><h1>Добавить модуль</h1><form id="course-create" method="post">
   <label>Название<input name="title" required maxlength="120"></label><label>Описание<textarea name="description" rows="3" maxlength="2000"></textarea></label>
   <button type="button" class="secondary" id="suggest-description">Подобрать описание</button><p class="hint">Описание подбирается по теме модуля и остаётся доступным для правки.</p><label>HTML-файл<input id="course-file" type="file" accept=".html,.htm,text/html"></label>
   <details><summary>Или вставить HTML</summary><label>Код страницы<textarea name="html" rows="12"></textarea></label></details>
   <label>Доступ студентам<select name="publication"><option value="0">Скрыт до публикации</option><option value="1">Опубликован</option></select></label><section class="course-sequence-note"><strong>Последовательное обучение</strong><p>Новый модуль добавляется в конец программы и автоматически открывается студенту после завершения предыдущих опубликованных модулей.</p></section><p role="status" id="create-status"></p><button>Добавить модуль</button></form></main>
   <script>document.getElementById('suggest-description').onclick=async()=>{
const f=document.getElementById('course-create'),b=document.getElementById('suggest-description'),o=document.getElementById('create-status');b.disabled=true;
try{const file=document.getElementById('course-file').files[0],source=file?await file.text():f.elements.html.value;
const r=await fetch('/admin/courses/describe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:f.elements.title.value,html:source})});
if(!r.ok)throw Error('Введите название модуля.');const data=await r.json();f.elements.description.value=data.description;o.textContent='Описание подготовлено. Его можно отредактировать.';}catch(e){o.textContent=e.message;}finally{b.disabled=false;}};
document.getElementById('course-create').addEventListener('submit',async e=>{
   e.preventDefault();const f=e.currentTarget,b=f.querySelector('button:not([type=button])'),o=document.getElementById('create-status');b.disabled=true;o.textContent='Загружаем модуль…';
   try{const file=document.getElementById('course-file').files[0],source=file?await file.text():f.elements.html.value;
   if(!source.trim())throw Error('Выберите HTML-файл или вставьте код.');
   const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:f.elements.title.value,description:f.elements.description.value,subject:f.elements.subject.value,html:source,visible:f.elements.publication.value==="1"})});
   if(!r.ok)throw Error('Не удалось добавить модуль. Проверьте файл и его размер.');
   const v=await r.json();location.href=v.url;
   }catch(err){o.textContent=err.message;b.disabled=false;}});</script>'''
   body=body.replace('<label>Название',academic.picker()+'<label>Название',1)
   def embed(filename):
    return json.dumps((p.ROOT/filename).read_text(),ensure_ascii=False).replace('<',r'\u003c')
   studio=(p.ROOT/'study-builder.html').read_text().replace('__PICKER__',academic.picker()).replace('__RUNTIME__',embed('study-template.html')).replace('__STYLE__',embed('study-shell.html'))
   body=body.replace('</form></main>','</form></details></main>',1).replace('<form id="course-create"',studio+'<details><summary>Импорт готовой HTML-страницы</summary><form id="course-create"',1)
   return p.response(start,p.page('Добавить модуль',body))
  if method!='POST':return message(start,'Недопустимый запрос','405 Method Not Allowed')
  target=None
  try:
   d=data(env);title=d.get('title','').strip();desc=d.get('description','').strip();source=d.get('html','')
   if not title or len(title)>120 or len(desc)>2000 or not isinstance(source,str) or not source.strip() or len(source.encode())>26_000_000:raise ValueError()
   if not desc:desc=student_tools.description(title,source)
   ident=secrets.token_hex(8)
   count=detected_lessons(source)
   with p.database() as db:
    if not db.execute('SELECT 1 FROM subjects WHERE id=?',(int(d['subject']),)).fetchone():raise ValueError()
   target=source_path(ident);target.parent.mkdir(mode=0o700,parents=True,exist_ok=True);target.write_text(source)
   with p.database() as db:
    db.execute('INSERT INTO extra_courses VALUES(?,?,?,?,?)',(ident,title,desc,int(d.get("visible") is True),count))
    academic.assign(db,ident,int(d['subject']))
   return p.response(start,json.dumps({'url':'/admin/courses/'+ident+'?view=settings'}),content_type='application/json')
  except Exception:
   if target:target.unlink(missing_ok=True)
   return message(start,'Не удалось добавить HTML-модуль')
 prefix='/admin/courses/' if path.startswith('/admin/') else '/modules/custom/'
 tail=path.removeprefix(prefix);ident=tail.split('/')[0]
 if not re.fullmatch('[a-f0-9]{16}',ident):return message(start,'Модуль не найден','404 Not Found')
 with p.database() as db:course=db.execute('SELECT rowid AS ordinal,* FROM extra_courses WHERE id=?',(ident,)).fetchone()
 if not course or (not active and not course['visible']):return message(start,'Модуль недоступен','404 Not Found')
 if active and tail==ident+'/editor' and path.startswith('/admin/'):
  import course_editor
  return course_editor.handle(env,start,ident,source_path(ident),active)
 if not active:
  with p.database() as db:
   if ident not in academic.account_modules(db,who[0]):return message(start,'Модуль недоступен','404 Not Found')
  locked=prerequisite(who[0],ident)
  if locked:return message(start,'Сначала завершите модуль «'+locked+'».','403 Forbidden')
 if ident=='c07f1c83cd8c4393' and tail.startswith(ident+'/attachment/'):
  if method not in ('GET','HEAD'):return message(start,'Недопустимый запрос','405 Method Not Allowed')
  import disk_portal
  filename=tail.split('/',2)[2]
  if filename not in ('food_wine_table.md', 'train.csv', 'valid.csv', 'test.csv', 'train.jsonl', 'valid.jsonl'):return message(start,'Файл не найден','404 Not Found')
  asset=disk_portal.ROOT/ident/'original'/filename
  if not asset.is_file() or asset.resolve()!=asset:return message(start,'Файл не найден','404 Not Found')
  return disk_portal.stream(env,start,asset)
 if tail.endswith('/access'):
  if method!='GET':return message(start,'Недопустимый запрос','405 Method Not Allowed')
  info={'allowed':True}
  if who and not active:
   with p.database() as db:
    saved=db.execute('SELECT completed FROM extra_work WHERE course=? AND account=?',(ident,who[0])).fetchone()
    info.update(account_id=who[0],lesson_policy=lesson_grants.stamp(lesson_grants.state(db,who[0],ident)),revision=admin_settings.revision(db,who[0],ident),finished=bool(saved and saved[0]>=course['lessons']))
  return p.response(start,json.dumps(info),content_type='application/json')
 params=parse_qs(env.get('QUERY_STRING',''));review=params.get('student',[''])[0] if active else ''
 account=int(review) if review.isdecimal() else who[0] if who and not active else None
 if path.startswith('/admin/'):
  if method=='POST':
   try:
    d=data(env,10000)
    with p.database() as db:
     if d.get('action')=='clear':
      if review.isdecimal():db.execute('DELETE FROM extra_events WHERE course=? AND account=?',(ident,int(review)))
      else:db.execute('DELETE FROM extra_events WHERE course=?',(ident,))
     else:
      title=d.get('title','').strip();desc=d.get('description','').strip()
      if not title or len(title)>120 or len(desc)>2000:raise ValueError()
      if 'subject' in d:
       if academic.role(active) not in academic.PLAN_MANAGERS or ident in (*os_lab.IDS,academic.LINUX):raise ValueError()
       academic.assign(db,ident,int(d['subject']))
      db.execute('UPDATE extra_courses SET title=?,description=?,visible=? WHERE id=?',(title,desc,int(d.get('visible')=='1'),ident))
    return p.redirect(start,path+('?view=settings' if params.get('view',[''])[0]=='settings' else ''))
   except Exception:return message(start,'Проверьте настройки')
  if params.get('view',[''])[0]=='settings':
   out=m.navbar()+f'<main class="catalog module-settings-page"><h1>Настройка модуля</h1><p class="course-sequence-note">Модуль открывается после завершения предыдущих опубликованных модулей.</p><form method="post" class="module-configuration"><label>Название<input name="title" value="{html.escape(course["title"],quote=True)}" required maxlength="120"></label><label>Описание<textarea name="description" rows="4" maxlength="2000">{html.escape(course["description"])}</textarea></label><label>Доступ студентам<select name="visible"><option value="1"{" selected" if course["visible"] else ""}>Опубликован</option><option value="0"{" selected" if not course["visible"] else ""}>Скрыт</option></select></label><button>Сохранить</button></form></main>'
   if academic.role(active) in academic.PLAN_MANAGERS and ident not in (*os_lab.IDS,academic.LINUX):
    with p.database() as db:
     subject=db.execute('SELECT subject FROM syllabus WHERE module=?',(ident,)).fetchone()
    out=out.replace('<label>Название',academic.picker(subject[0] if subject else None)+'<label>Название',1)
   if source_path(ident).is_file() and '<!-- KAB205 Studio -->' in module_media.source_text(source_path(ident))[:256]:
    out=out.replace('</main>',f'<a class="button" href="/admin/courses/new?edit={ident}">Открыть конструктор</a></main>',1)
   out=out.replace('</main>',(p.ROOT/'course-editor.html').read_text()+card_design.editor(ident)+'</main>',1)
   return p.response(start,p.page('Настройка модуля',out))
  n=max(0,course['lessons'])
  try:names=lesson_titles(module_media.prepared(source_path(ident))[0])
  except (OSError,UnicodeError):names=[]

  with p.database() as db:
   starts=module_timing.read(db,ident)
   linux=ident==academic.LINUX or ident in os_lab.IDS
   pwd_scope=admin_settings.password_scope(active,db) if linux else set()
   if linux:import linux_checks
   rows=db.execute("SELECT a.id,a.roster_id,r.name,r.group_code,coalesce(w.completed,0) completed,w.updated,CASE WHEN ? THEN w.payload END payload,(SELECT e.lesson FROM extra_events e WHERE e.course=? AND e.account=a.id AND typeof(e.lesson)='integer' AND e.lesson BETWEEN 1 AND ? AND e.lesson<=coalesce(w.completed,0) ORDER BY e.id DESC LIMIT 1) last_lesson FROM accounts a JOIN roster r ON r.id=a.roster_id LEFT JOIN extra_work w ON w.account=a.id AND w.course=? ORDER BY r.group_code,r.name",(linux,ident,n,ident)).fetchall()
   events=db.execute("SELECT e.*,r.name FROM extra_events e JOIN accounts a ON a.id=e.account JOIN roster r ON r.id=a.roster_id WHERE e.course=? AND typeof(e.lesson)='integer' AND e.lesson BETWEEN 1 AND ? ORDER BY e.id DESC LIMIT 100",(ident,n)).fetchall()
  search=params.get('q',[''])[0].strip();group=params.get('group',[''])[0];period=params.get('period',['all'])[0]
  since=int(time.time())-{'90':5400,'day':86400,'week':604800}.get(period,int(time.time()))
  groups=academic.relevant(ident)
  rows=[r for r in rows if r["group_code"] in groups and (not group or r['group_code']==group) and all(t in p.normalized(r['name']+' '+r['group_code']) for t in p.normalized(search).split())]
  fmt=params.get('format',[''])[0]
  if fmt in ('xlsx','csv'):return module_timing.export(start,rows,starts,course,fmt)
  ids={r['id'] for r in rows};events=[e for e in events if e['account'] in ids and e['happened']>=since]
  filters='<form method="get" class="filters"><label>Поиск студента<input name="q" type="search" value="'+html.escape(search,quote=True)+'" placeholder="Имя и фамилия"></label><label>Группа<select name="group"><option value="">Все группы</option>'+''.join('<option'+(' selected' if g==group else '')+'>'+html.escape(g)+'</option>' for g in groups)+'</select></label><label>История<select name="period">'+''.join('<option value="'+k+'"'+(' selected' if k==period else '')+'>'+v+'</option>' for k,v in [('all','За всё время'),('90','За последнюю пару'),('day','За последний день'),('week','За последнюю неделю')])+'</select></label><button>Показать</button></form>'
  out=m.navbar()+'<main class="catalog analytics"><h1>Аналитика</h1>'+lesson_grants.preview_menu("/modules/custom/"+ident,names,n)+filters+module_timing.overview(starts,rows,n)+'<h2>Прогресс студентов</h2>'+module_timing.links(group,search)+'<div class="table-scroll"><table><thead><tr><th>Студент</th><th>Группа</th><th>Прогресс</th><th>Последний урок</th><th>Время в модуле</th></tr></thead><tbody>'
  if linux:
   out=out.replace('class="catalog analytics"', 'class="catalog analytics op-analytics"')
   out='''<style>
   .op-analytics .table-scroll+h2{margin-top:30px}
   @media(max-width:767px){
    html[data-theme] body.staff-portal main.analytics.op-analytics .table-scroll table.staff-results tr>td:first-child{
     background:none!important;max-width:none!important;width:100%!important;min-width:0!important;position:static!important}
    .op-analytics td .student-work-button{width:100%;text-align:center}
   }
   </style>'''+out
  for r in rows:
   count=min(n,max(0,r['completed']));pct=round(count*100/n) if n else 0
   number=(r['last_lesson'] or count) if count else 0
   current_link=lesson_grants.review_link(f'/modules/custom/{ident}?student={r["id"]}',number)
   last=title_at(names,number) if count else 'Уроки пока не завершены'
   student=f'{student_faces.face(r["id"])}<span>{html.escape(r["name"])}</span>'
   link=f'/modules/custom/{ident}?student={r["id"]}'
   person=f'<a class="student-person" href="{link}">{student}</a>'
   actions=lesson_grants.link(r["roster_id"],ident) if course['visible'] else ''
   if linux:actions+=admin_settings.password_link(r['roster_id'],r['id'],r['group_code'] in pwd_scope)
   if linux:
    label='Открыть работу' if linux_checks.has_work(r["payload"]) else 'Открыть тренажёр'
    actions=f'<a class="student-work-button" href="{link}">{label}</a>'+actions
    person=f'<div class="student-person">{student}</div>'
   if actions:person+=f'<div class="analytics-actions">{actions}</div>'
   out+=f'<tr><td>{person}</td><td>{html.escape(r["group_code"])}</td><td><progress max="100" value="{pct}"></progress> {pct}%<br>{count} из {n}</td><td>{html.escape(last)}{current_link}</td><td>{module_timing.cell(starts,r,n)}</td></tr>'
  if not rows:out+='<tr><td colspan="5">Нет аутентифицированных студентов по выбранному фильтру.</td></tr>'
  out+='</tbody></table></div><h2>Завершённые уроки</h2><form method="post" onsubmit="return confirm(&quot;Очистить историю?&quot;)"><input type="hidden" name="action" value="clear"><button class="secondary">Очистить историю</button></form><div class="timeline">'
  for e in events:out+=f'<article><p class="student-person">{student_faces.face(e["account"])}{html.escape(e["name"])} · {html.escape(m.date_label(e["happened"]))}</p><p>Завершён урок {e["lesson"]} · {html.escape(title_at(names,e["lesson"]))}</p><a class="lesson-view-button" href="/modules/custom/{ident}?student={e["account"]}&amp;event={e["id"]}#lesson-{e["lesson"]-1}">Посмотреть урок</a></article>'
  return p.response(start,p.page('Аналитика',lesson_grants.ANALYTICS_STYLE+out+'</div></main>'))
 with p.database() as db:
  row=db.execute('SELECT r.id roster_id,r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE a.id=?',(account,)).fetchone() if account else None
  saved=db.execute('SELECT payload,completed FROM extra_work WHERE course=? AND account=?',(ident,account)).fetchone()
  snapshot=None
  if active and params.get('event',[''])[0].isdecimal():
   snapshot=db.execute('SELECT payload FROM extra_events WHERE id=? AND course=? AND account=?',(int(params['event'][0]),ident,account)).fetchone()
  if review and (not review.isdecimal() or not row or ident not in academic.account_modules(db,account)):
   return message(start,'Студент не найден','404 Not Found')
  if review and 'event' in params and not snapshot:return message(start,'Событие не найдено','404 Not Found')
  policy=lesson_grants.state(db,account,ident) if account and not active else {'through':-1,'lessons':{}}
 work=json.loads(snapshot[0]) if snapshot else json.loads(saved[0]) if saved else {'completed':0,'controls':[]}
 if not snapshot:
  with p.database() as db:work['__revision']=admin_settings.revision(db,account,ident)

 completed_review=bool(not active and saved and saved['completed']>=course['lessons'])
 readonly=bool(review) or completed_review
 work['account_id']=account
 if saved and not snapshot:work['completed']=saved['completed']
 profile={'name':row['name'] if row else m.administrator_profile(active)[0],'group':row['group_code'] if row else m.administrator_profile(active)[1]}
 if ident in os_lab.IDS:return os_lab.page(env,start,active,course,account,profile,tail,review,snapshot)
 if tail.endswith('/state') and method=='POST':
  if review or active or not who:return message(start,'Только просмотр','403 Forbidden')
  try:
   d=data(env,2_000_000);count=d.get('completed')
   if type(count) is not int or not 0<=count<=course['lessons']:raise ValueError()
   if type(d.get('account_id')) is not int or d['account_id']!=who[0]:return message(start,'Аккаунт изменился','403 Forbidden')
   payload=json.dumps(d,ensure_ascii=False);now=int(time.time())
   with p.database() as db:
    db.execute('BEGIN IMMEDIATE')
    if d.get('__revision',0)!=admin_settings.revision(db,who[0],ident):return p.response(start,'Обновите модуль.','409 Conflict')
    old=db.execute('SELECT completed,payload FROM extra_work WHERE course=? AND account=?',(ident,who[0])).fetchone()
    prev=old[0] if old else 0
    if prev>=course['lessons']:
     return p.response(start,'Завершённая работа доступна только для просмотра.','403 Forbidden',headers=[('X-Module-Finished','1')])
    access=lesson_grants.state(db,who[0],ident)
    oldwork=json.loads(old['payload']) if old else None
    d.pop(finish_step.KEY,None)
    checkpoint=finish_step.guard(db,start,who[0],ident,course['lessons'],admin_settings.revision(db,who[0],ident),prev,oldwork,access,d)
    if checkpoint is not None:return checkpoint
    if (count==course['lessons'])!=(d.pop('__finish_module',False) is True):
     return message(start,'Для завершения нажмите кнопку на последнем уроке.','409 Conflict')
    if not lesson_grants.may_save(access,ident,prev,count,d,oldwork):
     return p.response(start,'Доступ к уроку изменился. Обновите страницу.','409 Conflict')
    if ident==academic.LINUX:
     import linux_checks
     if not linux_checks.valid(d,prev,count,access,oldwork):return message(start,'Выполните шаги урока по порядку.','422 Unprocessable Entity')
    if count>prev+1:return message(start,'Проходите уроки последовательно.','422 Unprocessable Entity')
    if prerequisite_in(db,who[0],ident):return message(start,'Сначала завершите предыдущие модули','403 Forbidden')
    import exercise_time
    if count>prev:
     rows=exercise_time.studio_file(source_path(ident))
     if rows:
      lesson=rows[prev]
      values=d.get('aiWorkStorage') or {}
      for key,field in [('answer','answer'),('expected','result')]:
       required=lesson.get(key,'').strip()
       actual=values.get(f'lesson-{prev}.{field}','').strip()
       if required and (required.lower()!=actual.lower() if key=='answer' else required!=actual):
        return message(start,'Проверьте ответ и результат выполнения.','422 Unprocessable Entity')
     problem=exercise_time.practice_error(db,who[0],ident,prev,d,check_time=False)
     if problem:return p.response(start,problem,'422 Unprocessable Entity',headers=[('X-Practice-Gate','1')])
     early=exercise_time.early_submission(db,who[0],ident,prev,prev,start)
     if early is not None:return early
    count=max(prev,count);d["completed"]=count;d['__exercise_times']=exercise_time.record_changes(db,who[0],ident,oldwork,d);payload=json.dumps(d,ensure_ascii=False)
    if count==course['lessons']:
     return finish_step.stage(db,start,who[0],ident,count,admin_settings.revision(db,who[0],ident),d,now)
    db.execute('INSERT INTO extra_work VALUES(?,?,?,?,?) ON CONFLICT(course,account) DO UPDATE SET payload=excluded.payload,completed=excluded.completed,updated=excluded.updated',(ident,who[0],payload,count,now))
    if count>prev:db.executemany('INSERT INTO extra_events(course,account,lesson,happened,payload) VALUES(?,?,?,?,?)',[(ident,who[0],i,now,payload) for i in range(prev+1,count+1)])
   return p.response(start,json.dumps({'completed':count,'redirect':'/modules' if count>=course['lessons'] else None}),content_type='application/json')
  except Exception:return message(start,'Не удалось сохранить работу')
 if not active and method=='GET' and tail==ident:
  ticket=finish_step.ready(work,account,ident,course['lessons'],work['__revision'])
  if ticket and lesson_grants.available(policy,work['completed'],work['completed']):
   return finish_step.material(start,account,ident,course['lessons'],work['__revision'],ticket,course['title'])
 if not active and not lesson_grants.any_open(policy,work['completed'],course['lessons']):
  if tail.endswith('/content'):return p.response(start,'Уроки закрыты','403 Forbidden')
  return lesson_grants.waiting(start,account,ident,work.get('__revision',0),policy,completed_review)
 # Fixed same-origin paths preserve the authenticated role and HTTPS port.
 # The sandbox can request this action, but cannot supply a redirect target.
 navigation={'path':'/admin/courses/'+ident if review else '/modules'}
 if active and not review and academic.role(active) in m.COURSE_PICKER_ROLES:
  navigation['path']='/modules?'+urlencode({'from':ident})
 if review and ident==academic.LINUX:
  navigation['path']+='?'+urlencode({'group':row['group_code']})
 if tail.endswith('/content'):
  source=module_media.staff_document(source_path(ident),ident,active['login']) if active else module_media.document(source_path(ident),ident,who[0])
  # Keep a self-contained HTML document inside a sandbox. External dependencies are blocked.
  source=re.sub(r'<meta\b[^>]*http-equiv=["\x27]Content-Security-Policy["\x27][^>]*>','',source,flags=re.I)
  if '<head' not in source.lower():source='<!doctype html><html><head></head><body>'+source+'</body></html>'
  import exercise_time
  source=lesson_grants.prepare_extra(source,ident)
  if not active:source=module_completion.prepare_extra(source,ident==academic.LINUX)
  if not active and ident==academic.LINUX:source=source.replace('Всё верно. Можно продолжать.','Всё верно. Ответ принят.')
  with p.database() as db:
   exercise_times=work.get('__exercise_times',{}) if snapshot else exercise_time.read(db,account,ident) if account else {}
   if method=='GET' and account and not active and not readonly:module_timing.opened(db,account,ident)
  import appearance
  if review:source=exercise_time.bind_review(source,ident)
  seed=json.dumps({'reviewNow':time.time_ns()//1_000_000,'manualAccess':policy,'course':ident,'account_id':account,'navigation':navigation,'exerciseTimes':exercise_times,'title':course['title'],'profile':profile,'work':work,'review':bool(review),'completedReview':completed_review,'readOnly':readonly,'adminOwn':bool(active and not review),'lessons':course['lessons'],'canExport':bool(active and not review),'theme':(re.search(r'(?:^|;\s*)college_theme=(light|dark)(?:;|$)',env.get('HTTP_COOKIE','')).group(1) if re.search(r'(?:^|;\s*)college_theme=(light|dark)(?:;|$)',env.get('HTTP_COOKIE','')) else None)},ensure_ascii=False).replace('<','\\u003c')
  import disk_portal
  if ident==academic.LINUX:
   ticket=disk_portal.media_ticket(env,ident)
   import practice_tips
   source=practice_tips.linux(source)
   for number,duration in enumerate(('1:10','1:06','1:07','1:07','1:09','1:10'),1):
    for kind,ext in [('MOVIE','mp4'),('POSTER','jpg')]:
     source=source.replace(f'__LAB_{kind}_{number}__',f'/lesson-video/{ident}/op01-{number}.{ext}?ticket={ticket}')
    source=source.replace(f'__DURATION_{number}__',duration)
  video_map=json.loads((p.ROOT/'lesson_videos.json').read_text()).get(ident)
  inline_clips={'c07f1c83cd8c4393': [('scin14', 'Запрос погоды в HTTP Request', '0:18'), ('scin16', 'Передача ответа в поле Message', '0:06'), ('scin17', 'Проверка ответа в чате', '0:10'), ('scin18', 'Создание рабочего процесса в n8n', '0:06')], 'ffb7a34b1b2c4634': [('Jupyter_Notebook_Interface', 'Интерфейс Jupyter Notebook', '9:20'), ('10.3.8_jupyter', 'Оформление проектов в Jupyter Notebook', '10:52')]}.get(ident)
  if ident=='5ca11ea82259b85e':inline_clips=[('8.7.1_Ustanovka_jupyter_notebook', 'Установка Jupyter Notebook', '4:08')]
  if inline_clips:
   from lesson_posters import poster
   ticket=disk_portal.media_ticket(env,ident)
   for number,(clip,label,duration) in enumerate(inline_clips,1):
    url='/lesson-video/'+ident+'/Yandex_Practicum_'+clip+'.mp4?ticket='+ticket
    movie=('<figure class="n8n-film"><video controls playsinline preload="none" controlslist="nodownload" aria-label="'+html.escape(label,quote=True)+'" poster="'+poster(label,number)+'" src="'+url+'"></video>'
           '<figcaption><span>'+html.escape(label)+'</span><time>'+duration+'</time></figcaption></figure>')
    source=source.replace('<div data-movie="'+clip+'"></div>',movie,1)

  if video_map:
   ticket=disk_portal.media_ticket(env,ident)
   from lesson_posters import poster
   video_titles=lesson_titles(module_media.prepared(source_path(ident))[0])
   def video_block(index):
    if index>=len(video_map) or not video_map[index]:return ''
    media='<section class="lesson-video" style="box-sizing:border-box;height:auto;max-height:none;max-width:820px;width:100%;padding:clamp(8px,1.3vw,14px);margin:16px auto 24px;min-width:0;border:1px solid var(--border,#5b4933);border-radius:14px;background:var(--surface,#211b14)"><h2 style="margin:0 0 10px;font-size:1rem">Видео к теме урока</h2>'
    for part,name in enumerate(video_map[index]):
     number=sum(map(len,video_map[:index]))+part+1
     cover=poster(video_titles[index],number)
     url='/lesson-video/'+ident+'/Yandex_Practicum_'+name+'.mp4?ticket='+ticket
     media+='<p style="margin:8px 0;font-size:.85rem;opacity:.8">Видео '+str(number).zfill(2)+'</p><video controls controlslist="nodownload" oncontextmenu="return false" playsinline preload="none" poster="'+cover+'" aria-label="'+html.escape(video_titles[index],quote=True)+'" style="display:block;width:100%;aspect-ratio:16/9;object-fit:contain;max-height:55vh;background:#12100e;border-radius:8px;margin:0" src="'+url+'"></video>'
    return media+'</section>'
   blocks=[video_block(index) for index in range(len(video_map))]
   if "add(page,'h1',title);" in source:
    manifest=json.dumps(blocks,ensure_ascii=False).replace('<',chr(92)+'u003c')
    source=source.replace('<head>','<head>'+(p.ROOT/'lesson-video-placement.html').read_text(),1)
    source=source.replace('<head>','<head><script>window.lessonVideoBlocks='+manifest+';</script>',1)
    source=source.replace("add(page,'h1',title);","add(page,'h1',title);requestAnimationFrame(()=>{window.placeLessonVideos(page,current,window.lessonVideoBlocks[current]||'');});",1)
    source=source.replace('function render(){','function render(){document.querySelectorAll("video").forEach(v=>v.pause());if(document.pictureInPictureElement)document.exitPictureInPicture().catch(()=>{});',1)
   else:
    source=re.sub(r'<article\b[^>]*id="lesson-(\d+)"[^>]*>',lambda match:match[0]+video_block(int(match.group(1))),source)

   source=source.replace('function showLesson() {','function showLesson() { document.querySelectorAll("video").forEach(v=>{v.pause();});',1)
  if ident=='ad5346b1e4d61b9c':source=source.replace('</body>','<script>\n(()=>{\n const byURL={"https://example.invalid/material/copy": "guide-0", "https://www.rand.org/pubs/presentations/PTA2680-1.html": "guide-1", "https://www.theregister.com/2025/08/18/generative_ai_zero_return_95_percent/": "guide-2", "https://example.invalid/material/copy": "guide-3", "https://example.invalid/material/edit?usp=sharing": "guide-4", "https://example.invalid/material/copy": "guide-5", "https://example.invalid/material/copy": "guide-6", "https://developers.sber.ru/portal/products/gigachat-api": "guide-7", "https://yandex.cloud/en/services/yandexgpt": "guide-8", "https://mistral.ai/news/announcing-mistral-7b": "guide-9", "https://huggingface.co/t-tech/T-pro-it-2.0": "guide-10", "https://huggingface.co/deepseek-ai/DeepSeek-R1": "guide-11", "https://www.osp.ru/articles/2025/0324/13059305": "guide-12", "https://example.invalid/material/copy": "guide-13", "https://hh.ru/": "guide-14"};\n for(const item of document.querySelectorAll(\'a[href]\')){\n  const url=item.getAttribute(\'href\');\n  if(Object.hasOwn(byURL,url)){\n   item.dataset.out=byURL[url];\n   item.setAttribute(\'target\',\'_blank\');item.rel=\'noreferrer noopener\';\n  }\n }\n})();\n</script><script>\ndocument.addEventListener("click",event=>{\n const button=event.target.closest("[data-out]");\n if(!button||!event.isTrusted)return;\n event.preventDefault();\n parent.postMessage({type:"practice-resource",resource:button.dataset.out},"*");\n});\n</script>'+'</body>',1)
  if ident=='40736f1e08b8f81c':
   source=re.sub(r'(<template id="lesson-5-original">.*?)(</template>)',lambda m:m[1]+'<div class="lesson-links"><button class="lesson-out" type="button" data-out="out-2-5-0">Открыть Алису AI ↗</button></div>'+m[2],source,count=1,flags=re.S)
   source=re.sub(r'(<template id="lesson-12-original">.*?)(</template>)',lambda m:m[1]+'<div class="lesson-links"><button class="lesson-out" type="button" data-out="out-2-12-0">Открыть сервис «Нейроюрист» ↗</button></div>'+m[2],source,count=1,flags=re.S)
   source=source.replace('</body>','<script>\ndocument.addEventListener("click",event=>{\n const button=event.target.closest("[data-out]");\n if(!button||!event.isTrusted)return;\n event.preventDefault();\n parent.postMessage({type:"practice-resource",resource:button.dataset.out},"*");\n});\n</script>'+'</body>',1).replace('</head>','<style>\n.lesson-links{display:flex;flex-wrap:wrap;gap:.55rem;margin:1.2rem 0}\n.lesson-out{max-width:100%;height:auto;white-space:normal;overflow-wrap:anywhere;line-height:1.42;cursor:pointer;padding:.6rem .88rem;border:1px solid #b68644;border-radius:.65rem;background:transparent;color:inherit;font:inherit}\n.lesson-out:hover,.lesson-out:focus-visible{background:rgba(232,166,45,.16)}\nform.multi-quiz,form.multi-quiz fieldset,form.multi-quiz legend,form.multi-quiz label,form.multi-quiz label span{box-sizing:border-box;min-width:0;max-width:100%;overflow-wrap:anywhere}\nform.multi-quiz legend,form.multi-quiz label span{white-space:pre-wrap}\nform.multi-quiz input{flex-shrink:0}\nform.multi-quiz .code-choice{font: .92em/1.5 ui-monospace,monospace}\n</style>'+'</head>',1)
  if video_map or inline_clips:
   stop_script='''<script>
   document.addEventListener('play',e=>{if(e.target.tagName==='VIDEO')document.querySelectorAll('video').forEach(v=>{if(v!==e.target)v.pause()})},true);
   window.addEventListener('pagehide',()=>document.querySelectorAll('video').forEach(v=>v.pause()));
   new MutationObserver(()=>document.querySelectorAll('article[hidden] video').forEach(v=>{if(!v.paused)v.pause()})).observe(document.body,{subtree:true,attributes:true,attributeFilter:['hidden']});
   </script>'''
   source=source.replace('</body>',stop_script+'</body>')

  source=source.replace('__KAB205_IDENTITY__',json.dumps(profile,ensure_ascii=False).replace('<','\\u003c'))
  source=source.replace('class="profile-required"','class="account-ready"',1)
  shim="""<script>
window.courseSeed=SEED;
document.documentElement.dataset.theme=courseSeed.theme||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');window.__COURSE_REVIEW__=courseSeed.readOnly;window.__COURSE_COMPLETED__=courseSeed.completedReview;window.__COURSE_INITIAL_WORK__=courseSeed.work;
(()=>{
 const map=new Map(),initial=courseSeed.work;
 const store={getItem:k=>map.has(k)?map.get(k):(k.includes('active-profile')?JSON.stringify(courseSeed.profile):k.includes('work-v1')?JSON.stringify(initial):null),setItem:(k,v)=>{map.set(k,String(v));if(k.includes('work-v1')){try{window.courseNative=JSON.parse(v);window.dispatchEvent(new Event('course-native'))}catch{}}},removeItem:k=>map.delete(k)};
 try{Object.defineProperty(window,'localStorage',{value:store});}catch{}
})();
</script>""".replace('SEED',seed)
  source=source.replace("$('export').disabled=readonly;","$('export').disabled=false;").replace("  if(readonly) return;\n  const copy=document.documentElement.cloneNode(true);","  const copy=document.documentElement.cloneNode(true);")
  source=re.sub(r'(<head\b[^>]*>)',lambda m:m[0]+shim+lesson_grants.FRAME_RULES,source,count=1,flags=re.I)
  theme=(p.ROOT/'course-theme.css').read_text()+'\n.profile-gate{display:none!important}.export-work,.change-profile,#theme-toggle{display:none!important}body:not(:has(>nav)){display:block!important;max-width:1100px;margin:auto;padding:28px}body:not(:has(>nav))>main{padding:0!important}'
  source=re.sub(r'</head\s*>',lambda m:'<style>'+theme+'</style></head>',source,count=1,flags=re.I)
  if ident in ('ffb7a34b1b2c4634','5ca11ea82259b85e') and review:
   source=source.replace('if(active||readOnly)return;', 'if(active)return;').replace('if(!readOnly)row.append(p.run,p.stop,p.reset);','if(!readOnly)row.append(p.run,p.stop,p.reset);else row.append(p.run,p.stop,p.reset);')
   # Trial changes live in this editor only. Keep the readOnly guard in record().
   source=source.replace('p.editor.readOnly=readOnly;', 'p.editor.readOnly=false;').replace("readOnly?'Только просмотр':", "readOnly?'Устный опрос · изменения не сохраняются':")
   source=source.replace('p.reset.onclick=()=>{', '''p.reset.textContent='Вернуть оригинал';
   const note=el('p','trial-note','Устный опрос · это временная копия. Работа студента не изменяется.');
   p.editor.addEventListener('input',e=>e.stopPropagation());
   p.editor.addEventListener('change',e=>e.stopPropagation());
   window.addEventListener('pagehide',change);
   p.reset.onclick=()=>{change();p.out.textContent='';p.editor.dispatchEvent(new CustomEvent('trial-change'));return;''').replace("box.append(label,p.prompt,p.editor,row,p.status,p.out);","box.append(label,p.prompt,note,p.editor,row,p.status,p.out);")
  import exercise_time
  adapter=('' if ident==academic.LINUX else (p.ROOT/'course-adapter.js').read_text())+'\n'+(p.ROOT/'exercise-time.js').read_text()+('' if review else exercise_time.games(ident))
  source=re.sub(r'</body\s*>',lambda m:'<script>'+adapter+'</script></body>',source,count=1,flags=re.I)
  import course_icons
  source=source.replace('</body>',appearance.decor(module=True)+'</body>',1)
  source=source.replace('</body>',exercise_time.navigation_formats(ident,course['lessons'])+(p.ROOT/'mobile-ui.html').read_text()+'</body>')
  with p.database() as db:source=course_icons.numbered(source,academic.number(db,ident))
  if video_map:source=source.replace('</body>',(p.ROOT/'lesson-player.html').read_text()+'</body>')
  source=source.replace('</body>',(p.ROOT/'lesson-sidebar.html').read_text()+'</body>',1)
  source=source.replace('</body>',(p.ROOT/'editor-assist.html').read_text()+'</body>',1)
  if active:
   with p.database() as db:can_edit=lesson_grants.may_edit(active,db)
   if can_edit:source=source.replace('</body>',(p.ROOT/'review-locks.html').read_text()+'</body>',1)
  if not active and who:
   import attendance
   source=source.replace('</body>',attendance.FRAME+'</body>',1)
  policy="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
  # Only the reviewed pandas modules may load the portal's static Python runtime.
  if ident in ('ffb7a34b1b2c4634','5ca11ea82259b85e'):
   runtime=' '.join('https://'+host+port+'/python-runtime/' for host in ('kab205.test','admin.kab205.test','www.kab205.test') for port in ('',':2053'))
   policy=policy.replace("script-src 'unsafe-inline';","script-src 'unsafe-inline' 'wasm-unsafe-eval' "+runtime+"; worker-src blob:; font-src data:;").replace("connect-src 'none';","connect-src "+runtime+";")
  if not active:
   end=module_completion.LOCKED if completed_review else module_completion.NOTE
   source=source.replace('</body>',end+'</body>',1)
  if '<script id="studio-data" type="application/json">' in source:policy+='; worker-src blob:'
  source=source.replace('</body>',(p.ROOT/'study-shell.html').read_text()+'</body>',1)
  return p.response(start,source,headers=[('Content-Security-Policy',policy)])
 # Outer frame owns server communication, never the uploaded HTML.
 query=urlencode({k:v[0] for k,v in params.items()});src='/modules/custom/'+ident+'/content'+('?' + query if query else '')
 heading=('Мои результаты · ' if completed_review else 'Работа студента · ')+profile['name']+' · '+profile['group'] if readonly else course['title']
 out=''
 if readonly:
  if not completed_review:out+=m.breadcrumbs()
  out+=f'<header class="course-head">{student_faces.face(account)}<h1>{html.escape(heading)}</h1><span id="save-status">Только просмотр</span>'
  if completed_review:
   out='<header class="course-head" data-module-finished><h1>Модуль завершён</h1><span id="save-status" role="status">Только просмотр</span>'
  if review and ident==academic.LINUX:
   import linux_checks
   label='Оригинал защищён' if linux_checks.has_work((snapshot or saved or [None])[0]) else 'Команд ещё нет · пробный запуск'
   out=out.replace('>Только просмотр</span>', '>'+label+'</span>')
  if review:
   import review_modules
   out+=review_modules.control(active,account,ident)
  if review and course['visible']:
   with p.database() as db:student_policy=lesson_grants.state(db,account,ident)
   done=saved['completed'] if saved else 0
   size=course['lessons']
   opened=sum(lesson_grants.available(student_policy,i,done) for i in range(size))
   out+=lesson_grants.link(row['roster_id'],ident,f'Уроки · {opened} из {size}')
  if not completed_review:
   out+=f'<a class="button secondary" href="{html.escape(navigation["path"],quote=True)}">К аналитике</a>'
  out+='</header>'
 else:
  out+='<span id="save-status" class="module-save-indicator" role="status" aria-live="polite"></span>'
  if active:
   import review_modules
   out+=review_modules.personal(active,ident)
 if not readonly:out+='<style>html,body{height:100%;margin:0!important;padding:0!important;overflow:hidden!important}body>.course-frame{position:fixed!important;inset:0!important;display:block!important;width:100%!important;height:100dvh!important;min-height:0!important;max-height:none!important;margin:0!important;border:0!important}</style>'
 if readonly:out+='<style>html,body{height:100%;margin:0!important;padding:0!important;overflow:hidden!important}body{display:flex!important;flex-direction:column}.breadcrumbs,.course-head{flex:0 0 auto}.course-head{padding:10px 16px!important;gap:8px!important}.course-head h1{font-size:clamp(16px,3vw,22px)!important;margin:0!important}body>.course-frame{flex:1 1 0!important;height:0!important;min-height:0!important;width:100%!important}.course-head a{padding:8px 12px!important;min-height:40px;white-space:normal!important;text-align:center}.course-head{flex-wrap:wrap}.course-head h1{overflow-wrap:anywhere;min-width:0}@media(max-width:680px){.course-head{display:flex!important;flex-wrap:wrap!important}.course-head h1{flex:1 1 60%;font-size:15px!important}.course-head a{font-size:14px!important;flex:1 1 40%;min-width:0}.course-head #save-status{font-size:14px;width:100%}}html[data-theme] body.staff-frame > .course-head > a.lesson-access-link{display:inline-flex!important;align-items:center;justify-content:center;flex:0 0 auto!important;min-height:42px!important;margin:0!important;font-size:14px!important}@media(max-width:680px){html[data-theme] body.staff-frame > .course-head:has(.lesson-access-link) h1{flex:1 0 100%!important}html[data-theme] body.staff-frame > .course-head:has(.lesson-access-link) #save-status{flex:1 1 0!important;min-width:0!important;padding-left:0!important;line-height:1.3;font-size:12px!important}html[data-theme] body.staff-frame > .course-head > a.lesson-access-link{padding:7px 10px!important;max-width:51%}}</style>'
 out+='<style>html body.diagram-open :is(#theme-toggle,#save-status,#complete-course){visibility:hidden!important;pointer-events:none!important}</style>'
 out+=f'<iframe class="course-frame" title="{html.escape(course["title"],quote=True)}" sandbox="allow-scripts allow-downloads" allow="fullscreen *; picture-in-picture *" allowfullscreen src="{html.escape(src,quote=True)}"></iframe>'
 if not readonly and not active and ident!=academic.LINUX:
  template=module_media.prepared(source_path(ident))[0]
  if all(key not in template for key in ('window.aiLlmModule','window.__KAB_AI_WORK__','lesson-complete')):
   out+='<button id="complete-course" class="course-finish" '+('disabled' if work['completed']<course['lessons']-1 else '')+'>Завершить урок</button>'
 js="""<script>
const frame=document.querySelector('iframe'),status=document.getElementById('save-status');
let state=INITIAL,writing=false,pending=false;
const transitions=[];
let finalizing=false;
function enqueue(work,finish=false){
 if(READONLY||finalizing||!work||!Number.isInteger(work.completed))return;
 if(work.completed===TOTAL&&!finish)return;
 if(finish&&work.completed!==TOTAL)return;
 state=work;
 const endButton=document.getElementById('complete-course');
 if(endButton)endButton.disabled=finish||work.completed!==TOTAL-1;
 if(finish){finalizing=true;work={...work,__finish_module:true};frame.inert=true}
 if(transitions.length&&transitions.at(-1).completed===work.completed)transitions[transitions.length-1]=work;
 else transitions.push(work);
 if(!writing)save();
}
window.addEventListener('message',e=>{if(e.source!==frame.contentWindow)return;if(e.data?.type==='sidebar-width-request'){let width=0;try{width=Number(localStorage.getItem('college-lesson-width'))}catch{}frame.contentWindow.postMessage({type:'sidebar-width-restore',width},'*')}else if(e.data?.type==='sidebar-width-save'){const width=Number(e.data.width);if(width>=230&&width<=720)try{localStorage.setItem('college-lesson-width',String(width))}catch{}}});
// A sandboxed document has an opaque origin: authenticate its WindowProxy,
// not an origin string. Ignore all destinations/URLs in the message payload.
function diagramState(open){
 document.body.classList.toggle('diagram-open',open);
}
window.addEventListener('message',e=>{
 if(e.source===frame.contentWindow&&e.data?.type==='diagram-view')diagramState(e.data.open===true);
});
frame.addEventListener('load',()=>diagramState(false));
window.addEventListener('message',e=>{if(e.source!==frame.contentWindow||e.data?.type!=='course-home')return;location.assign(HOME_PATH);});
async function save(){if(READONLY)return;if(writing){pending=true;return;}writing=true;pending=false;status.textContent=finalizing?'Завершаем модуль…':'Автосохранение…';
const submitted=transitions[0]||state;let retry=false;try{const r=await fetch('/modules/custom/ID/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...submitted,account_id:TIMER_ACCOUNT,__revision:INITIAL_REVISION})});if(r.headers.get('X-Module-Finished')==='1'){transitions.length=0;pending=false;location.reload();return;}if(r.status===403||r.status===404){transitions.length=0;pending=false;location.replace('/modules');return;}if(r.status===409){transitions.length=0;pending=false;location.reload();return;}if(r.headers.has('X-Final-Ready')){transitions.length=0;pending=false;location.replace(location.pathname);return;}if(r.headers.get('X-Practice-Gate')==='1'){transitions.length=0;pending=false;location.reload();return;}if(r.status===422||r.status===400){transitions.length=0;pending=false;finalizing=false;frame.inert=false;status.textContent='Этап не сохранён. Проверьте задания и обновите урок.';return;}if(!r.ok)throw Error();const result=await r.json();status.textContent='';
if(transitions[0]===submitted)transitions.shift();
if('ID'==='ad5346b1e4d61b9c' && submitted.aiWorkStorage){
 const values={};
 for(const key of ['lesson-10.project-link','lesson-19.project-link']){
  if(typeof submitted.aiWorkStorage[key]==='string')values[key]=submitted.aiWorkStorage[key];
 }
 frame.contentWindow.postMessage({type:'project-saved',values},'*');
}
if(result.redirect==='/modules'){transitions.length=0;pending=false;window.notifyModuleFinished();}}
catch{status.textContent='Нет связи. Повторяем сохранение…';retry=true;setTimeout(save,5000)}
finally{writing=false;if(!retry&&(pending||transitions.length))save();}}
window.addEventListener('message',e=>{if(e.source!==frame.contentWindow||!e.data||e.data.type!=='course-save'||READONLY)return;enqueue(e.data.work,e.data.finish===true);});
window.addEventListener('message',async e=>{if(e.source!==frame.contentWindow||e.data?.type!=='exercise-time'||READONLY)return;const d=e.data;try{if(!['GET','POST'].includes(d.action))return;const r=await fetch('/exercise-time?course=ID',{cache:'no-store',...(d.action==='POST'?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({course:'ID',exercise:d.exercise,account_id:TIMER_ACCOUNT,revision:state.__revision||0})}:{})});const data=await r.json().catch(()=>null);frame.contentWindow.postMessage({type:'exercise-time-result',request:d.request,ok:r.ok&&!!data,status:r.status,data},'*')}catch{frame.contentWindow.postMessage({type:'exercise-time-result',request:d.request,ok:false},'*')}});
document.getElementById('complete-course')?.addEventListener('click',()=>{if(state.completed===TOTAL-1)enqueue({...state,completed:TOTAL},true);});
function sendTheme(){frame.contentWindow.postMessage({type:'course-theme',mode:document.documentElement.dataset.theme},'*');}
frame.addEventListener('load',()=>{sendTheme();if(location.hash)frame.contentWindow.postMessage({type:'course-go',hash:location.hash},'*');});
window.addEventListener('college-theme',sendTheme);


</script>"""
 js=js.replace('HOME_PATH',json.dumps(navigation['path'])).replace('TIMER_ACCOUNT',json.dumps(account)).replace('INITIAL_REVISION',str(work.get('__revision',0))).replace('INITIAL',json.dumps(work).replace('<','\\u003c')).replace('READONLY','true' if readonly or active or not who else 'false').replace('ID',ident).replace('TOTAL',str(course['lessons']))
 if ident==academic.LINUX:
  references=['https://ubuntu.com/desktop','https://ubuntu.com/tutorials/command-line-for-beginners','https://ubuntu.com/server/docs/how-to/security/user-management/','https://ubuntu.com/server/docs/how-to/software/package-management/','https://ubuntu.com/server/docs/how-to/networking/configure-networks/','https://ubuntu.com/server/docs/how-to/security/openssh-server/']
  js+='''<script>window.addEventListener('message',e=>{
   const n=e.data?.lesson;
   if(e.source!==frame.contentWindow||e.data?.type!=='op01-reference'||!Number.isInteger(n)||!navigator.userActivation.isActive)return;
   const dest=REPLACE_REFS[n];if(dest)window.open(dest,'_blank','noopener,noreferrer');
  });</script>'''.replace('REPLACE_REFS',json.dumps(references))
 # The sandbox can refer only to a checked resource in this course, during a user gesture.
 resources={'c07f1c83cd8c4393': {'cloud': 'https://console.yandex.cloud/', 'n8n': 'https://docs.n8n.io/workflows/export-import/', 'omdb': 'https://www.omdbapi.com/', 'dataset': 'https://huggingface.co/datasets/papluca/language-identification'}}.get(ident)

 extra_refs={'c07f1c83cd8c4393': {'out-4-21-0': 'https://yandex.cloud/ru/docs/ai-studio/pricing', 'out-4-21-1': 'https://yandex.cloud/ru/price-list', 'out-4-23-0': 'https://yandex.cloud/ru/blog/posts/2025/05/retrieval-augmented-generation-basics', 'out-4-25-0': 'https://example.invalid/material/copy', 'out-4-25-1': 'https://example.invalid/material/copy'}, 'ffb7a34b1b2c4634': {'out-6-4-0': 'https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.read_csv.html', 'out-6-14-0': 'https://www.markdownguide.org/basic-syntax/'}, 'ad5346b1e4d61b9c': {'guide-0': 'https://example.invalid/material/copy', 'guide-1': 'https://www.rand.org/pubs/presentations/PTA2680-1.html', 'guide-2': 'https://www.theregister.com/2025/08/18/generative_ai_zero_return_95_percent/', 'guide-3': 'https://example.invalid/material/copy', 'guide-4': 'https://example.invalid/material/edit?usp=sharing', 'guide-5': 'https://example.invalid/material/copy', 'guide-6': 'https://example.invalid/material/copy', 'guide-7': 'https://developers.sber.ru/portal/products/gigachat-api', 'guide-8': 'https://yandex.cloud/en/services/yandexgpt', 'guide-9': 'https://mistral.ai/news/announcing-mistral-7b', 'guide-10': 'https://huggingface.co/t-tech/T-pro-it-2.0', 'guide-11': 'https://huggingface.co/deepseek-ai/DeepSeek-R1', 'guide-12': 'https://www.osp.ru/articles/2025/0324/13059305', 'guide-13': 'https://example.invalid/material/copy', 'guide-14': 'https://hh.ru/'}, '40736f1e08b8f81c': {'out-2-5-0': 'https://alice.yandex.ru/', 'out-2-12-0': 'https://neurolegal.ya.ru/expert'}}.get(ident)
 if ident=='ffb7a34b1b2c4634':
  extra_refs={**(extra_refs or {}),
              'strings-0': 'https://habr.com/ru/companies/smartengines/articles/744300/',
              'strings-1': 'https://builtin.com/data-science/fuzzy-matching-python',
              'strings-2': 'https://www.robinlinacre.com/introducing_splink/',
             }
 if extra_refs:resources={**(resources or {}),**extra_refs}
 if ident=='c07f1c83cd8c4393':resources={**(resources or {}),**{'asset-9-0': 'https://yandex.cloud/ru/docs/ai-studio/concepts/tuning/', 'asset-9-1': 'https://yandex.cloud/ru/docs/ai-studio/concepts/resources/dataset', 'asset-9-2': 'https://yandex.cloud/ru/docs/ai-studio/concepts/limits', 'asset-9-3': 'https://yandex.cloud/ru/docs/ai-studio/operations/classifier/additionally-trained', 'asset-19-0': 'https://yandex.cloud/en/docs/ai-studio/pricing', 'asset-20-0': 'https://app.linpp2009.com/en/token-counter-visualizer', 'asset-20-1': 'https://yandex.cloud/ru/docs/ai-studio/concepts/generation/tokens'}}
 if ident=='c07f1c83cd8c4393':resources={**(resources or {}),**{'file-0': '/modules/custom/c07f1c83cd8c4393/attachment/food_wine_table.md', 'file-1': '/modules/custom/c07f1c83cd8c4393/attachment/train.csv', 'file-2': '/modules/custom/c07f1c83cd8c4393/attachment/valid.csv', 'file-3': '/modules/custom/c07f1c83cd8c4393/attachment/test.csv', 'file-4': '/modules/custom/c07f1c83cd8c4393/attachment/train.jsonl', 'file-5': '/modules/custom/c07f1c83cd8c4393/attachment/valid.jsonl'}}
 if resources:
  safe_links=resources
  js+="""<script>
(()=>{
 const links=__LINKS__;
 window.addEventListener('message',e=>{
  if(e.source!==frame.contentWindow||e.data?.type!=='practice-resource')return;
  const key=e.data.resource;
  if(typeof key!=='string'||!Object.hasOwn(links,key)||!navigator.userActivation?.isActive)return;
  if(links[key].startsWith('/modules/custom/c07f1c83cd8c4393/attachment/')){
   const file=document.createElement('a');
   file.href=links[key];
   document.body.append(file);file.click();file.remove();return;
  }
  window.open(links[key],'_blank','noopener,noreferrer');
 });
})();
</script>""".replace('__LINKS__',json.dumps(safe_links))
 import course_icons
 if not active:out=module_completion.watch(ident,account,work.get('__revision',0),lesson_grants.stamp(policy),completed_review)+out
 with p.database() as db:tab_number=academic.number(db,ident)
 return p.response(start,course_icons.numbered(p.page(course['title'],out+js,module=True),tab_number),headers=[('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")])
