import finish_step
import academic
import student_faces
import module_media
import card_design
import html,json,re,time,sqlite3
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import parse_qs,urlencode
from http.cookies import SimpleCookie
import portal as p
import courses
import student_profile
import password_recovery
import admin_settings
import lesson_grants
import module_timing
import python_checks
import exercise_time
import owner_accounts
import group_overview

ADMIN_CONTEXT=ContextVar("admin_profile",default=None)
REQUEST_PATH=ContextVar("admin_path",default="/admin")
REQUEST_QUERY=ContextVar("admin_query",default="")
ADMIN_PROFILES={
 "siteadmin":("Администратор портала","Администратор"),
 "staffmember":("Преподаватель СПО","Преподаватель СПО"),
 "staffalias":("Преподаватель СПО","Преподаватель СПО"),
 "portalowner":("Владелец портала","Администратор"),
 "testadmin":("Тестовый администратор","Администратор")
}
def administrator_profile(active):
 row=owner_accounts.profile(active['login'])
 fallback=ADMIN_PROFILES.get(active['login'],(active['login'],'Администратор'))
 if row:return ((row['name'] if row['name'] and row['name']!=active['login'] else fallback[0]), 'Старший администратор' if row['role']=='owner' else owner_accounts.ROLES[row['role']])
 return fallback

def setup():
 card_design.setup()
 courses.setup()
 student_profile.setup()
 password_recovery.setup()
 admin_settings.setup()
 exercise_time.setup()
 python_checks.setup()
 with p.database() as db:
  db.executescript("""
  CREATE TABLE IF NOT EXISTS learning_events(id INTEGER PRIMARY KEY,account_id INTEGER NOT NULL,lesson INTEGER NOT NULL,kind TEXT NOT NULL,happened INTEGER NOT NULL);
  CREATE INDEX IF NOT EXISTS learning_events_account_time ON learning_events(account_id,happened);
  CREATE TABLE IF NOT EXISTS student_work(account_id INTEGER PRIMARY KEY,payload TEXT NOT NULL,updated INTEGER NOT NULL);
  CREATE TABLE IF NOT EXISTS progress(account_id INTEGER PRIMARY KEY, completed INTEGER NOT NULL DEFAULT 0, updated INTEGER);
  CREATE TABLE IF NOT EXISTS module_meta(id INTEGER PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL);
  INSERT OR IGNORE INTO module_meta VALUES(1,'Базовый Python','Основы языка, работа с данными и практические упражнения.');
  """)
 with p.database() as db:
  if 'snapshot' not in [r[1] for r in db.execute('PRAGMA table_info(learning_events)')]:
   db.execute('ALTER TABLE learning_events ADD COLUMN snapshot TEXT')
  module_timing.setup(db)

def identity(env):
 c=SimpleCookie()
 try:c.load(env.get('HTTP_COOKIE',''))
 except Exception:return None
 token=c.get('__Host-kab205-admin')
 if not token:return None
 with p.database() as db:
  active=db.execute('SELECT login FROM admin_sessions WHERE token=? AND expires>?',(p.digest(token.value),time.time())).fetchone()
  if active:
   row=owner_accounts.profile(active['login'],db)
   if row and row['disabled']:return None
  return active

def student(env):
 with p.database() as db:
  return db.execute('SELECT accounts.id FROM sessions JOIN accounts ON accounts.id=sessions.account_id WHERE token_hash=? AND expires>? AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=accounts.roster_id AND sa.blocked=1)',(p.digest(p.get_cookie(env)),time.time())).fetchone()

def total():
 return module_media.lesson_count(p.MODULE_PATH)

def form(data):
 return {k:v[0] for k,v in parse_qs(data.decode('utf-8')).items()}



def breadcrumbs():
 path=REQUEST_PATH.get();query=parse_qs(REQUEST_QUERY.get())
 items=[("Управление кабинетом","/admin")]
 def add_student(roster=None,account=None):
  with p.database() as db:
   row=db.execute("SELECT id,name,group_code FROM roster WHERE id=?",(roster,)).fetchone() if roster else db.execute("SELECT r.id,r.name,r.group_code FROM roster r JOIN accounts a ON a.roster_id=r.id WHERE a.id=?",(account,)).fetchone()
  if row:
   items.append((row["group_code"],"/admin/students?"+urlencode({"group":row["group_code"]})))
   items.append((row["name"],"/admin/student-settings/"+str(row["id"])))
  return row
 if path=="/modules":items=[("Учебные модули","/modules")]
 elif path=="/admin/academics":
  items.append(("Направления и группы","/admin/academics"))
  selected=query.get("g",[""])[0]
  if selected in p.GROUPS:items.append((selected,""))
 elif path=="/admin/attendance":
  items.append(("Посещаемость","/admin/attendance"))
  selected=query.get("group",[""])[0]
  if selected in p.GROUPS:items.append((selected,""))
 elif path=="/admin/modules":items.append(("Настройки модулей",""))
 elif path=="/admin/module" or path.startswith("/admin/courses/") or path.startswith("/modules/custom/") or path.startswith("/admin/student/"):
  items.append(("Настройки модулей","/admin/modules"))
  python=path=="/admin/module" or path.startswith("/admin/student/")
  ident="python" if python else path.split("/")[3]
  if ident=="new":items.append(("Добавить модуль",""))
  elif ident!="describe":
   if python:number=1;title="Базовый Python";analytics="/admin/module"
   else:
    with p.database() as db:rows=db.execute("SELECT id,title FROM extra_courses ORDER BY rowid").fetchall()
    with p.database() as db:number=academic.number(db,ident)
    title=next((r["title"] for r in rows if r["id"]==ident),"Модуль");analytics="/admin/courses/"+ident
   if number:
    settings=query.get('view',[''])[0]=='settings'
    items.extend([(str(number)+" модуль · "+title,analytics+'?view=settings'),("Настройка модуля" if settings else "Аналитика",analytics+('?view=settings' if settings else ''))])
   sid=path.rsplit("/",1)[1] if path.startswith("/admin/student/") else query.get("student",[""])[0]
   if sid.isdecimal():
    add_student(account=int(sid))
    items.append(("Работа студента" if path.startswith(("/admin/student/","/modules/custom/")) else "Аналитика студента",""))
 elif path.startswith("/admin/student-settings/"):
  items.append(("Управление учениками","/admin/students"))
  sid=path.rsplit("/",1)[1]
  if sid.isdecimal():add_student(roster=int(sid))
  items.append(("Доступ",""))
 elif path=="/admin/students/add":items.extend([("Управление учениками","/admin/students"),("Добавить студента","")])
 elif path=="/admin/students":
  items.append(("Управление учениками","/admin/students"))
  group=query.get("group",[""])[0]
  if group in p.GROUPS:items.append((group,""))
 elif path.startswith('/admin/groups/'):
  group=group_overview.group_code(path)
  items.append(('Сводка группы '+group,''))
 elif path=='/admin/staff':items.append(('Управление сотрудниками',''))
 elif path=="/admin/backups":items.append(("Резервные копии",""))
 elif path=="/admin/password-requests":items.append(("Уведомления",""))
 return '<nav class="breadcrumbs" aria-label="Путь по разделам">'+''.join(('<a href="'+html.escape(url,quote=True)+'">'+html.escape(label)+'</a>') if url and i<len(items)-1 else '<span aria-current="page">'+html.escape(label)+'</span>' for i,(label,url) in enumerate(items))+'</nav>'

def navbar():
 active=ADMIN_CONTEXT.get()
 name,role=administrator_profile(active) if active else ("","Администратор")
 staff=owner_accounts.profile(active['login']) if active else None
 if staff and staff['role']=='external':
  return '<header class="admin-header"><a class="admin-brand" href="/modules">Учебные модули</a><div class="admin-account"><div class="admin-identity"><strong>'+html.escape(name)+'</strong><span>'+html.escape(role)+'</span></div><form method="post" action="/admin/logout"><button class="logout">Выйти</button></form></div></header>'
 backup_link='<a class="nav-button" href="/admin/backups">Резервные копии</a>' if active and active['login']=='portalowner' else ''
 import backup_notices
 pending=password_recovery.count()+backup_notices.count(active)
 alerts='<a class="recovery-alert" href="/admin/password-requests" title="Уведомления" aria-label="Уведомления: '+str(pending)+'"><svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/></svg><span class="notification-count">'+str(pending)+'</span></a>'
 return '<header class="admin-header"><a class="admin-brand" href="/modules"><img src="/college.png" alt="Колледж Царицыно"><span>Портал преподавателя</span></a><nav class="tabs admin-tabs"><a class="nav-button" href="/disk/connect">Материалы</a><a class="nav-button" href="/modules">Модули</a><a class="nav-button" href="/admin">Управление</a>'+backup_link+'</nav>'+alerts+'<div class="admin-account"><div class="admin-identity"><strong>'+html.escape(name)+'</strong><span>'+html.escape(role)+'</span></div><form method="post" action="/admin/logout"><button class="logout">Выйти</button></form></div></header>'+breadcrumbs()+'<script>document.querySelectorAll(".admin-tabs a").forEach(a=>{const current=a.pathname==="/modules"?location.pathname==="/modules":(a.pathname==="/admin/backups"?location.pathname==="/admin/backups":location.pathname.startsWith("/admin")&&location.pathname!=="/admin/backups");if(current)a.setAttribute("aria-current","page")});</script>'

def external_catalog(start):
 # External identities can preview modules, including hidden previews as before,
 # but never receive management or student analytics links.
 with p.database() as db:
  meta=db.execute('SELECT title,description FROM module_meta WHERE id=1').fetchone()
  rows=db.execute('SELECT id,title,description FROM extra_courses ORDER BY rowid').fetchall()
  subjects=academic.mapping(db)
  numbers={row['id']:academic.number(db,row['id']) for row in rows}
 modules=[('python',meta[0],meta[1],1,'/modules/python')]+[(r['id'],r['title'],r['description'],numbers[r['id']],'/modules/custom/'+r['id']) for r in rows]
 cards=''
 for ident,title,description,number,url in modules:
  label=academic.module_label(subjects[ident]) if ident in subjects else ''
  cards+='<article class="module">'+card_design.cover(ident,title,number,gear=False)+'<div class="module-body"><p class="eyebrow">'+label+'Модуль '+str(number)+'</p><h2>'+html.escape(title)+'</h2><p>'+html.escape(description)+'</p><a class="button" href="'+url+'">Открыть модуль</a></div></article>'
 return p.response(start,p.page('Модули',navbar()+'<main class="catalog"><h1>Учебные модули</h1><div class="admin-module-grid">'+cards+'</div></main>'))

COURSE_PICKER_ROLES = ('owner', 'admin', 'teacher')

PICKER_STYLE="""<style>
main.catalog :is(.year-grid,.year-back,.year-title){--line:#ded5c9;--panel:#fff;--ink:#302820;--muted:#735f4a}
html[data-theme=dark] main.catalog :is(.year-grid,.year-back,.year-title){--line:#3a4043;--panel:#1c2022;--ink:#f3eee6;--muted:#c0bbb4}
main.catalog .year-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,386px),1fr));gap:clamp(16px,2vw,28px);margin-top:24px}
main.catalog .year-grid .year-card{min-width:0;display:flex;flex-direction:column;overflow:hidden;border:1px solid var(--line);border-radius:20px;text-decoration:none!important;background:var(--panel);color:var(--ink)!important;transition:border-color .15s,box-shadow .15s}
main.catalog .year-card:is(:hover,:focus-visible){border-color:#e09a25;box-shadow:0 6px 20px #0001}
main.catalog .year-card:focus-visible,main.catalog .year-back:focus-visible{outline:3px solid #ec9f20;outline-offset:3px}
.year-card .year-cover{position:relative;isolation:isolate;overflow:hidden;display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:144px;padding:24px clamp(18px,2.4vw,36px);background:linear-gradient(112deg,#302013,#60391a);color:#ffc367}
.year-card .year-cover:before{content:"";position:absolute;inset:0;z-index:-1;background-image:linear-gradient(currentColor 1px,transparent 1px),linear-gradient(90deg,currentColor 1px,transparent 1px);background-size:22px 22px;opacity:.10;mask-image:linear-gradient(100deg,transparent 24%,black)}
.year-card .year-cover[data-color="1"]{background:linear-gradient(112deg,#0f2c31,#19534e);color:#70e1c0}
.year-card .year-cover[data-color="2"]{background:linear-gradient(112deg,#1d2541,#344b7d);color:#a6cfff}
html[data-theme=light] .year-card .year-cover{background:linear-gradient(112deg,#fff1ce,#ffe0af);color:#954c09}
html[data-theme=light] .year-card .year-cover[data-color="1"]{background:linear-gradient(112deg,#e1f6ef,#b8e4de);color:#125f52}
html[data-theme=light] .year-card .year-cover[data-color="2"]{background:linear-gradient(112deg,#edf2ff,#cbdbff);color:#304f95}
main.catalog .year-card .year-cover h2{color:#fff9ed!important;margin:6px 0 0;font:750 clamp(32px,3vw,46px)/1.12 system-ui;letter-spacing:-.03em}
html[data-theme=light] main.catalog .year-card .year-cover h2{color:#211d16!important}
.year-card .year-label{font:650 15px/1.35 system-ui;overflow-wrap:anywhere;color:inherit!important}
.year-card .year-cover svg{flex:0 0 auto;width:clamp(90px,10vw,148px);height:auto;color:inherit}
.year-card .year-info{padding:clamp(18px,2.4vw,34px);display:flex;flex-direction:column;flex:1;gap:16px;min-width:0}
.year-card .year-subject{display:grid;gap:6px;line-height:1.38;font-size:clamp(17px,1.3vw,21px);font-weight:600;overflow-wrap:anywhere}
.year-card .year-subject small{font-size:14px;letter-spacing:.025em;color:var(--muted)!important}
.year-card .year-actions{margin-top:auto;padding-top:20px;border-top:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;font-size:15px}
.year-card .year-go{color:#241600!important;background:#f4aa21;border-radius:10px;display:inline-flex;align-items:center;gap:12px;padding:10px 16px;min-height:44px;font:650 16px/1.3 system-ui}
.year-card:hover .year-go{background:#ffbc41}
main.catalog a.year-back{display:inline-flex;align-items:center;gap:10px;min-height:44px;font-size:16px;text-decoration:none;color:var(--ink)!important}
main.catalog .year-back:hover{text-decoration:underline}
main.catalog .year-title{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px 24px;margin:12px 0 26px}
main.catalog .year-title h1{margin:0;overflow-wrap:anywhere}
main.catalog .year-title span{font-size:17px;color:var(--muted)!important}
main.catalog[data-course-scope] .admin-module-grid>.module:only-child{max-width:530px!important}
@media(min-width:891px){main.catalog[data-course-scope] .syllabus-tools{grid-template-columns:repeat(2,minmax(0,1fr)) auto}}
@media(max-width:550px){
 .year-card .year-cover{padding:18px;min-height:114px}
 .year-card .year-go{font-size:14px;padding:9px 12px;gap:8px}
 .year-card .year-actions{font-size:14px;padding-top:14px}
 main.catalog .year-grid{margin-top:16px}
}
</style>"""

def module_count_label(size):
 suffix='модулей' if 11<=size%100<=14 else ('модуль' if size%10==1 else 'модуля' if 2<=size%10<=4 else 'модулей')
 return f'{size} {suffix}'

def course_tile(key,group):
 year,track=key
 href=html.escape('/modules?'+urlencode({'course':year,'track':track}),quote=True)
 subjects=''.join(f'<div class="year-subject"><small>{html.escape(code)}</small>{html.escape(title)}</div>' for code,title in sorted(group['subjects'].values()))
 if track=='ИС':
  art='<rect x="14" y="12" width="116" height="78" rx="9"/><path d="M14 32h116M32 46l12 11-12 11M53 68h24"/><path d="M26 22h1m8 0h1m8 0h1" stroke-width="4"/>'
 else:
  art='<path d="M11 70l61 25 61-25M11 56l61 25 61-25"/><path d="M11 38L72 10l61 28-61 28z" fill="currentColor" fill-opacity=".09"/><path d="M57 31l-13 7 13 7m30-14 13 7-13 7M68 48l8-20"/>'
 return f"""<a class="year-card" href="{href}">
  <div class="year-cover" data-color="{(year-1)%3}"><div><div class="year-label">Направление {html.escape(track)}</div><h2>{year} курс</h2></div>
  <svg aria-hidden="true" viewBox="0 0 144 106" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{art}</svg></div>
  <div class="year-info">{subjects}<div class="year-actions"><span>{module_count_label(len(group['modules']))}</span><span class="year-go">Открыть курс <span aria-hidden="true">→</span></span></div></div></a>"""

def catalog(start):
 active=ADMIN_CONTEXT.get()
 staff=owner_accounts.profile(active['login']) if active else None
 if staff and staff['role']=='external':return external_catalog(start)
 picker=bool(staff and staff['role'] in COURSE_PICKER_ROLES)
 scope=None
 with p.database() as db:
  if picker:
   items=db.execute("""SELECT s.year,s.track,s.id,s.code,s.title,m.module
    FROM subjects s JOIN syllabus m ON m.subject=s.id
    WHERE m.module='python' OR EXISTS(SELECT 1 FROM extra_courses c WHERE c.id=m.module)
    ORDER BY s.year,s.track,s.code""").fetchall()
  meta=db.execute('SELECT title,description FROM module_meta WHERE id=1').fetchone()
  base_visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
 opening='<main class="catalog"><header class="module-section-header"><h1>Учебные модули</h1></header>'
 if picker:
  groups={}
  params=parse_qs(REQUEST_QUERY.get())
  source=params.get('from',[''])[0]
  selected=None
  for year,track,subject,code,title,ident in items:
   key=(year,track)
   group=groups.setdefault(key,{'subjects':{},'modules':set()})
   group['subjects'][subject]=(code,title)
   group['modules'].add(ident)
   if (source and ident==source) or (not source and [str(year)]==params.get('course') and [track]==params.get('track')):selected=key
  if selected is None:
   tiles=''.join(course_tile(k,g) for k,g in groups.items())
   body='<div class="year-grid">'+tiles+'</div>' if tiles else '<p>Пока нет курсов с модулями.</p>'
   return p.response(start,p.page('Выбор курса',navbar()+PICKER_STYLE+'<main class="catalog"><h1>Выберите курс</h1>'+body+'</main>'))
  scope=groups[selected]['modules']
  year,track=selected
  opening=PICKER_STYLE+f'<main class="catalog" data-course-scope><a class="year-back" href="/modules"><span aria-hidden="true">←</span> Все курсы</a><div class="year-title"><h1>{year} курс · {html.escape(track)}</h1><span>{module_count_label(len(scope))}</span></div>'
 cards=''
 if scope is None or 'python' in scope:
  cards=f'<article class="module">{card_design.cover("python",meta[0],1,gear=True)}<div class="module-body"><p class="eyebrow">{academic.module_label()}Модуль 1 · {total()} уроков</p><h2>{html.escape(meta[0])}</h2><p>{html.escape(meta[1])}</p><p class="module-visibility {'is-open' if base_visible else 'is-hidden'}"><span aria-hidden="true"></span>{'Открыт студентам' if base_visible else 'Скрыт от студентов'}</p><div class="module-card-actions"><a class="button" href="/modules/python">Открыть модуль</a><a class="button secondary" href="/admin/module">Аналитика</a></div></div></article>'
 cards+=courses.cards(True,show_settings=False,scope=scope)
 return p.response(start,p.page('Модули',navbar()+opening+'<div class="admin-module-grid">'+cards+'</div></main>'))


def course_completion(db):
 cmap=academic.curriculum(db)
 published={r[0] for r in db.execute('SELECT id FROM extra_courses WHERE visible=1')}
 if db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:published.add('python')
 totals={g:len(v & published) for g,v in cmap.items()}
 done={}
 for a,g,mid in db.execute("""SELECT a.id,r.group_code,'python' FROM accounts a JOIN roster r ON a.roster_id=r.id JOIN progress pr ON pr.account_id=a.id WHERE pr.completed>=?
 UNION ALL SELECT a.id,r.group_code,c.id FROM accounts a JOIN roster r ON a.roster_id=r.id JOIN extra_work w ON w.account=a.id JOIN extra_courses c ON c.id=w.course WHERE w.completed>=c.lessons""",(total(),)):
  if mid in published and mid in cmap.get(g,()):done[a]=done.get(a,0)+1
 return totals,done

def student_settings(start,notice=''):
 with p.database() as db:
  rows=db.execute('SELECT r.id,r.group_code,r.name,a.id account_id,a.email,coalesce(pr.completed,0) completed FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id LEFT JOIN progress pr ON pr.account_id=a.id ORDER BY r.group_code,r.search_name').fetchall()
  visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
  totals,course_done=course_completion(db)
  cohorts=academic.assignments(db)
  can_password=admin_settings.password_scope(ADMIN_CONTEXT.get(),db)
  can_transfer=academic.role(ADMIN_CONTEXT.get()) in academic.GROUP_MANAGERS
 n=total()
 opts=''.join(f'<option>{html.escape(g)}</option>' for g in p.GROUPS)
 out=navbar()+f'<main class="catalog"><h1>Управление учениками</h1><p role="status">{html.escape(notice)}</p><p class="student-tools-bar"><a class="button" href="/admin/students/add">＋ Добавить студента</a> {'<a class="button secondary" href="/admin/academics">Группы и импорт</a>' if can_transfer else ''} {'<a class="button secondary" href="/admin/students?view=password">Смена пароля студента</a>' if can_password else ''}</p>'
 out+='<div class="student-search"><label>Поиск студента<input type="search" id="student-search" placeholder="Имя, фамилия или почта" autocomplete="off"></label><label>Группа<select id="student-group"><option value="">Все группы</option>'+''.join('<option>'+html.escape(g)+'</option>' for g in p.GROUPS)+'</select></label><button type="button" id="collapse-groups">Свернуть все</button><p id="search-count" role="status"></p></div>'
 for group in p.GROUPS:
  course_count=totals[group]
  parallel=[k for k,v in cohorts.items() if k==group or can_transfer and (v['year'],v['track'])==(cohorts[group]['year'],cohorts[group]['track'])]
  members=[r for r in rows if r['group_code']==group]
  out+=f'<details class="group" data-student-group="{html.escape(group,quote=True)}"><summary>{html.escape(group)} · {cohorts[group]["year"]} курс · {len(members)} студентов</summary><div class="student-list">'
  for r in members:
   options=''.join(f'<option{" selected" if g==group else ""}>{g}</option>' for g in parallel)
   completed=course_done.get(r['account_id'],0);percent=round(100*completed/course_count) if course_count else 0
   out+=f'<form method="post" class="student"><input type="hidden" name="action" value="student"><input type="hidden" name="id" value="{r["id"]}"><input type="hidden" name="expected_group" value="{html.escape(group,quote=True)}"><div class="student-name-field">{student_faces.face(r["account_id"])}<label>Фамилия и имя<input name="name" required maxlength="160" value="{html.escape(r["name"],quote=True)}"></label></div><label>Группа<select name="group">{options}</select></label><p>{html.escape(r["email"] or "")}<br>{student_faces.status(r["account_id"])}<br><span class="student-course-summary"><strong>{completed} из {course_count}</strong> модулей завершено</span><progress aria-label="Завершённые модули" max="{max(course_count,1)}" value="{completed}"></progress></p><div class="student-row-actions"><button type="submit" class="student-save-button" hidden disabled>Сохранить</button><a class="button student-access-button" href="/admin/student-settings/{r["id"]}">Доступ</a>{admin_settings.password_link(r['id'],r['account_id'],group in can_password)}<button type="submit" class="secondary student-delete-button" name="delete_student" value="{r["id"]}" formnovalidate data-name="{html.escape(r["name"],quote=True)}" data-group="{html.escape(r["group_code"],quote=True)}" onclick="return confirm(&quot;Удалить студента &quot;+this.dataset.name+&quot; из группы &quot;+this.dataset.group+&quot;? Учётная запись, ответы и прогресс будут удалены.&quot;)">Удалить</button></div></form>'
  out+='</div></details>'
 out+='</main>'
 return p.response(start,p.page('Управление',out+DIRECTORY_CSS+SEARCHJS+STUDENT_DIRTY_JS))

def dashboard(start,notice=''):
 return admin_settings.overview(start)


def core_application_students_post(env,start):
 def respond(status,headers):
  headers=[(k,'/admin/students' if k.lower()=='location' and v=='/admin' else v) for k,v in headers]
  start(status,headers)
 return core_application(env,respond,lambda e,s:p.response(s,'','404 Not Found'))


def lesson_names():
 source=module_media.prepared(p.MODULE_PATH)[0]
 bodies=re.findall(r'<section\b[^>]*class="lesson-page"[^>]*>(.*?)</section>',source,re.S)
 names=[]
 for i,body in enumerate(bodies):
  match=re.search(r'<h[12][^>]*>(.*?)</h[12]>',body,re.S)
  names.append(html.unescape(re.sub('<[^>]+>','',match[1])) if match else 'Урок '+str(i+1))
 return names

def date_label(ts):
 if not ts:return 'Нет данных'
 from datetime import datetime
 from zoneinfo import ZoneInfo
 return datetime.fromtimestamp(ts,ZoneInfo('Europe/Moscow')).strftime('%d.%m.%Y %H:%M')


def module_configuration(start,notice=''):
 with p.database() as db:
  meta=db.execute('SELECT title,description FROM module_meta WHERE id=1').fetchone()
  visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
 out=navbar()+f'<main class="catalog module-settings-page"><h1>Настройка модуля</h1><p role="status">{html.escape(notice)}</p><form method="post" class="module-configuration"><input type="hidden" name="action" value="meta"><label>Название<input name="title" value="{html.escape(meta[0],quote=True)}" required maxlength="120"></label><label>Описание<textarea name="description" rows="4" maxlength="2000">{html.escape(meta[1])}</textarea></label><label>Доступ студентам<select name="visible"><option value="1"{" selected" if visible else ""}>Опубликован</option><option value="0"{" selected" if not visible else ""}>Скрыт</option></select></label><button>Сохранить</button></form></main>'
 out=out.replace('</main>',(p.ROOT/'course-editor.html').read_text()+card_design.editor('python')+'</main>',1)
 return p.response(start,p.page('Настройка модуля',out))

def editor(start,query,notice=''):
 params=parse_qs(query)
 if params.get('view',[''])[0]=='settings':return module_configuration(start,notice)
 names=lesson_names();n=len(names)
 group=params.get('group',[''])[0];sid=params.get('student',[''])[0];period=params.get('period',['all'])[0];search=params.get('q',[''])[0].strip()
 if group not in p.GROUPS:group=''
 if not sid.isdecimal():sid=''
 since=int(time.time())-{'90':5400,'day':86400,'week':604800}.get(period,0) if period in ('90','day','week') else 0
 with p.database() as db:
  meta=db.execute('SELECT title,description FROM module_meta WHERE id=1').fetchone()
  starts=module_timing.read(db,'python')
  rows=db.execute('SELECT a.id,a.roster_id,a.email,r.name,r.group_code,coalesce(pr.completed,0) completed,nullif(max(coalesce(w.updated,0),coalesce(pr.updated,0)),0) updated FROM accounts a JOIN roster r ON r.id=a.roster_id LEFT JOIN progress pr ON pr.account_id=a.id LEFT JOIN student_work w ON w.account_id=a.id ORDER BY r.group_code,r.name').fetchall()
  events=db.execute('SELECT e.*,r.name,r.group_code FROM learning_events e JOIN accounts a ON a.id=e.account_id JOIN roster r ON r.id=a.roster_id WHERE e.happened>=? AND e.kind=? ORDER BY e.id DESC LIMIT 2000',(since,'complete')).fetchall()
 groups=academic.relevant('python')
 selected=[r for r in rows if r["group_code"] in groups and (not group or r['group_code']==group) and (not sid or str(r['id'])==sid) and all(t in p.normalized(r['name']+' '+r['email']+' '+r['group_code']) for t in p.normalized(search).split())]
 selected_ids={r['id'] for r in selected}
 events=[r for r in events if r['account_id'] in selected_ids][:150]
 completed=sum(r['completed']>=n for r in selected)
 out=navbar()+f'{lesson_grants.ANALYTICS_STYLE}<main class="catalog analytics"><header><p class="eyebrow">БАЗОВЫЙ PYTHON</p><h1>Аналитика</h1><p role="status">{html.escape(notice)}</p></header>'+lesson_grants.preview_menu("/modules/python",names,n)
 opts='<option value="">Все группы</option>'+''.join(f'<option{" selected" if g==group else ""}>{g}</option>' for g in groups)
 out+=f'<form method="get" class="filters"><label>Поиск студента<input type="search" name="q" value="{html.escape(search,quote=True)}" placeholder="ФИО или почта"></label><label>Группа<select name="group">{opts}</select></label><label>История<select name="period"><option value="all">За всё время</option><option value="90"{" selected" if period=="90" else ""}>За последнюю пару</option><option value="day"{" selected" if period=="day" else ""}>За последний день</option><option value="week"{" selected" if period=="week" else ""}>За последнюю неделю</option></select></label><button>Показать</button></form>'
 out+=f'<div class="stats"><article><strong>{len(selected)}</strong> студентов</article><article><strong>{completed}</strong> завершили модуль</article><article><strong>{n}</strong> урока в модуле</article></div>{module_timing.overview(starts,selected,n)}<h2>Прогресс студентов</h2><p><a class="button secondary" href="/admin/export?group={html.escape(group)}&amp;student={sid}&amp;{html.escape(urlencode({"q":search}),quote=True)}">Скачать CSV</a> <a class="button" href="/admin/export?format=xlsx&amp;group={html.escape(group)}&amp;student={sid}&amp;{html.escape(urlencode({"q":search}),quote=True)}">Скачать Excel</a></p><div class="table-scroll"><table><thead><tr><th>Студент</th><th>Группа</th><th>Прогресс</th><th>Последний урок</th><th>Время в модуле</th></tr></thead><tbody>'
 for r in selected:
  count=min(n,max(0,r['completed']));pct=round(count*100/n) if n else 0
  review=lesson_grants.review_link(f'/admin/student/{r["id"]}',count)
  last=names[count-1] if count else 'Уроки пока не завершены'
  out+=f'<tr><td><a class="student-person" href="/admin/student/{r["id"]}">{student_faces.face(r["id"])}<span>{html.escape(r["name"])}</span></a><div class="analytics-actions">{lesson_grants.link(r["roster_id"],"python")}</div></td><td>{html.escape(r["group_code"])}</td><td><progress max="100" value="{pct}"></progress> {pct}%<br>{count} из {n}</td><td>{html.escape(last)}{review}</td><td>{module_timing.cell(starts,r,n)}</td></tr>'
 if not selected:out+='<tr><td colspan="5">Нет аутентифицированных студентов по выбранному фильтру.</td></tr>'
 out+=f'</tbody></table></div><h2>Завершённые уроки</h2><form method="post" onsubmit="return confirm(&quot;Очистить историю? Прогресс и ответы сохранятся.&quot;)"><input type="hidden" name="action" value="clear_history"><input type="hidden" name="student" value="{sid}"><input type="hidden" name="group" value="{group}"><button class="secondary">Очистить историю</button></form><p class="hint"></p><div class="completed-lessons-grid">'
 for e in events:
  idx=e['lesson']-1;name=names[idx] if 0<=idx<n else 'Урок '+str(idx+1)
  action='Завершён урок' if e['kind']=='complete' else 'Открыт урок'
  out+=f'<a class="completed-lesson-card" href="/admin/student/{e["account_id"]}?event={e["id"]}#lesson-{idx}">{student_faces.face(e["account_id"])}<span class="completed-lesson-info"><strong>{html.escape(name)}</strong><span>{html.escape(e["name"])} · {html.escape(e["group_code"])}</span><small>Урок {e["lesson"]} · {date_label(e["happened"])}</small><span class="lesson-view-button">Посмотреть урок</span></span></a>'
 if not events:out+='<p>Действий за выбранное время пока нет.</p>'
 return p.response(start,p.page('Аналитика',out+'</div></main>'))

def review_module(env,start,account):
 params=parse_qs(env.get('QUERY_STRING',''))
 with p.database() as db:
  row=db.execute('SELECT r.name,r.group_code,r.id roster_id FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE a.id=?',(account,)).fetchone()
  saved=db.execute('SELECT payload FROM student_work WHERE account_id=?',(account,)).fetchone()
  progress=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
  event=None
  if params.get('event',[''])[0].isdecimal():
   event=db.execute("SELECT snapshot FROM learning_events WHERE id=? AND account_id=? AND kind='complete'",(int(params['event'][0]),account)).fetchone()
  timers=exercise_time.read(db,account,'python') if not event else {}
 if not row or row['group_code'] not in academic.relevant('python'):return p.response(start,'Студент не найден','404 Not Found')
 if 'event' in params and not event:return p.response(start,'Событие не найдено','404 Not Found')
 work=json.loads(event['snapshot']) if event and event['snapshot'] else json.loads(saved[0]) if saved else {'completed':progress[0] if progress else 0,'drafts':{},'solutions':{},'answers':{}}
 with p.database() as db:unlocked=admin_settings.lesson_access(db,account)
 source=module_media.staff_document(p.MODULE_PATH,'python',identity(env)['login']).replace('class="profile-required"','class="account-ready"',1)
 profile={'name':row['name'],'group':row['group_code']}
 source=source.replace('__KAB205_IDENTITY__',json.dumps(profile,ensure_ascii=False).replace('<','\\u003c'))
 if event:timers=work.get('__exercise_times',{}) if event['snapshot'] else {}
 settings='<script>window.__EXERCISE_TIME_REVIEW__=true;window.__EXERCISE_NOW__='+str(time.time_ns()//1_000_000)+';window.__EXERCISE_TIMES__='+json.dumps(timers,ensure_ascii=False).replace('<','\\u003c')+';</script>'
 settings+='<script>window.__COURSE_REVIEW__=true;window.__COURSE_INITIAL_WORK__='+json.dumps(work,ensure_ascii=False).replace('<','\\u003c')+';</script>'
 if not event:
  current=min(max(0,int(work.get('completed',0))),total()-1)
  settings+='<script>if(!location.hash)history.replaceState(null,"","#lesson-'+str(current)+'");</script>'
 source=source.replace('<head>','<head>'+settings,1)
 source=source.replace('</head>',(p.ROOT/'student-faces.html').read_text()+'</head>',1)
 source=source.replace("img-src data:","img-src 'self' data:")
 badge_line="badge.textContent = (window.__COURSE_REVIEW__ && !window.__COURSE_COMPLETED__ ? 'Работа студента · ' : '') + identity.name + ' · ' + identity.group;"
 badge_image=json.dumps(student_faces.face(account)).replace('<','\u003c')
 source=source.replace(badge_line,badge_line+"badge.insertAdjacentHTML('afterbegin',"+badge_image+");badge.classList.add('student-review-identity');",1)

 banner=f'<aside class="review-banner"><strong>{student_faces.face(account)}{html.escape(row["name"])} <small>{html.escape(row["group_code"])}</small></strong><span class="review-tag">Работа студента · Только просмотр</span><a href="/admin/module?student={account}">← К аналитике</a></aside>'
 import review_modules
 banner=banner.replace('</aside>',review_modules.control(identity(env),account,'python')+'</aside>')
 if not event:banner=banner.replace('</aside>',lesson_grants.link(row['roster_id'],'python')+'</aside>')
 if not saved:banner+='<div class="review-note">У студента пока нет сохранённой работы. Открыта пустая копия для проверки.</div>'
 banner=breadcrumbs()+banner
 source=source.replace('<body>','<body class="admin-work-review">'+banner,1)
 source=source.replace('</head>','<style>.review-banner{position:sticky;top:0;grid-column:1/-1;background:#12100e;color:white;display:flex;gap:18px;align-items:center;padding:16px;z-index:10000;flex-wrap:wrap}.review-banner a{color:#f1a627}.review-banner span{color:#f1a627}.review-note{grid-column:1/-1;padding:12px;background:#fff3cc}textarea:read-only{background:#f8f6f1}.review-banner{position:static;background:#fffaf2;color:#12100e;border-bottom:1px solid #e3d6c6;padding:18px 26px;box-shadow:0 4px 20px #12100e08}.review-banner strong{font-size:20px}.review-banner small{font-size:14px;color:#756859;margin-left:10px}.review-banner .review-tag{background:#f9e3d9;color:#9e371f;padding:6px 12px;border-radius:20px;font-size:13px}.review-banner a{margin-left:auto;background:#12100e;color:white;border-radius:8px;padding:9px 16px;text-decoration:none}.review-note{font-size:14px}</style></head>',1)
 source=source.replace('</head>','<style>body.admin-work-review{grid-template-rows:auto auto auto auto 1fr}.admin-work-review>.breadcrumbs,.admin-work-review>.review-banner,.admin-work-review>.review-note,.admin-work-review>.profile-card{grid-column:1/-1;position:static!important;height:auto!important;max-height:none!important}.admin-work-review>nav:not(.breadcrumbs){grid-column:1;grid-row:5}.admin-work-review>main{grid-column:2;grid-row:5;min-width:0;width:100%}@media(max-width:767px){body.admin-work-review{display:block!important}.admin-work-review>nav:not(.breadcrumbs){height:auto!important;position:static!important}.admin-work-review>main{width:100%;margin:0}}</style></head>',1)
 import course_icons
 source=source.replace('</head>','<script>window.__COURSE_UNLOCKED__='+str(unlocked)+';</script></head>',1)
 source=source.replace("const lastUnlocked = Math.min(completed, pages.length - 1);","const lastUnlocked = Math.min(Math.max(completed,Number(window.__COURSE_UNLOCKED__)||0), pages.length - 1);")
 source=source.replace("document.querySelectorAll('textarea,input').forEach(el=>{el.readOnly", "document.querySelectorAll('main textarea,main input').forEach(el=>{el.readOnly")
 source=source.replace("document.querySelectorAll('select').forEach(el=>el.disabled=true)", "document.querySelectorAll('main select').forEach(el=>el.disabled=true)")
 source=source.replace("document.querySelectorAll('button').forEach(el=>{if(!el.classList", "document.querySelectorAll('main button').forEach(el=>{if(!el.classList")
 access_css=(p.ROOT/'portal.css').read_text().split('.lesson-access-button{',1)[1]
 source=source.replace('</head>','<style>.lesson-access-button{'+access_css+'</style></head>',1)
 source=admin_settings.prepare_lesson_access(source,account)
 # Preserve the analytics return link when rendering a review.
 source=re.sub(r'<a href="/modules" style="[^"]*">К модулям</a>','',source)
 import appearance
 source=source.replace('</body>',appearance.decor(module=True)+'</body>',1)
 source=source.replace('</body>',exercise_time.navigation_formats('python',total())+(p.ROOT/'mobile-ui.html').read_text()+'<script>'+(p.ROOT/'exercise-time.js').read_text()+'</script></body>',1)
 source=source.replace('</body>',(p.ROOT/'lesson-sidebar.html').read_text()+'</body>',1)
 source=source.replace('</body>',(p.ROOT/'review-python.html').read_text()+'</body>',1)
 source=source.replace('</body>',(p.ROOT/'editor-assist.html').read_text()+'</body>',1)
 source=re.sub(r'<meta\b[^>]*http-equiv=["\x27]Content-Security-Policy["\x27][^>]*>','',source,flags=re.I)
 policy="default-src 'none'; script-src 'unsafe-inline' 'self'; connect-src 'self'; worker-src blob:; style-src 'self' 'unsafe-inline'; font-src data:; img-src 'self' data:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
 return p.response(start,course_icons.numbered(source,1),headers=[("Content-Security-Policy",policy)])

def export_progress(env,start):
 import csv,io
 params=parse_qs(env.get('QUERY_STRING',''));group=params.get('group',[''])[0];sid=params.get('student',[''])[0];search=params.get('q',[''])[0].strip()
 if group not in p.GROUPS:group=''
 if not sid.isdecimal():sid=''
 names=lesson_names();n=len(names)
 with p.database() as db:
  starts=module_timing.read(db,'python')
  rows=db.execute('SELECT r.name,r.group_code,a.id,a.email,coalesce(pr.completed,0) completed,nullif(max(coalesce(w.updated,0),coalesce(pr.updated,0)),0) updated FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id LEFT JOIN progress pr ON pr.account_id=a.id LEFT JOIN student_work w ON w.account_id=a.id ORDER BY r.group_code,r.name').fetchall()
  title=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
 out=io.StringIO(newline='');writer=csv.writer(out,delimiter=';');groups=academic.relevant('python')
 writer.writerow(['Модуль','Студент','Группа','Почта','Завершено уроков','Всего уроков','Процент','Последний завершённый урок','Последнее сохранение (МСК)',*module_timing.EXPORT_COLUMNS])
 def cell(v):
  v=str(v or '')
  return "'"+v if v.lstrip().startswith(('=','+','-','@')) else v
 for r in rows:
  if r['group_code'] not in groups:continue
  if group and r['group_code']!=group:continue
  if any(t not in p.normalized(r['name']+' '+(r['email'] or '')+' '+r['group_code']) for t in p.normalized(search).split()):continue
  if sid and str(r['id'])!=sid:continue
  count=min(n,r['completed']);last=names[count-1] if count else ''
  writer.writerow([cell(title),cell(r['name']),cell(r['group_code']),cell(r['email']),count,n,round(100*count/n) if n else 0,cell(last),date_label(r['updated']),*module_timing.export_values(starts,r,n)])
 if params.get('format')==['xlsx']:
  import class_exports
  return class_exports.excel(start,out.getvalue(),'kab205-progress')
 return p.response(start,out.getvalue().encode('utf-8-sig'),content_type='text/csv; charset=utf-8',headers=[('Content-Disposition','attachment; filename="kab205-progress.csv"')])

def application(env,start,fallback):
 path_token=REQUEST_PATH.set(env.get("PATH_INFO","/admin"))
 query_token=REQUEST_QUERY.set(env.get("QUERY_STRING",""))
 token=ADMIN_CONTEXT.set(identity(env))
 try:return core_application(env,start,fallback)
 finally:
  ADMIN_CONTEXT.reset(token)
  REQUEST_PATH.reset(path_token)
  REQUEST_QUERY.reset(query_token)


def delete_student(db,ident):
 if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
 student=db.execute('SELECT id FROM roster WHERE id=?',(ident,)).fetchone()
 if not student:raise ValueError('Student not found')
 account=db.execute('SELECT id FROM accounts WHERE roster_id=?',(ident,)).fetchone()
 if account:
  key=account[0]
  for table,column in [('sessions','account_id'),('progress','account_id'),('student_work','account_id'),('learning_events','account_id'),('student_details','account'),('password_requests','account'),('extra_work','account'),('extra_events','account'),('work_revision','account'),('course_permissions','account'),('lesson_access','account'),('lesson_overrides','account')]:
   db.execute('DELETE FROM '+table+' WHERE '+column+'=?',(key,))
  db.execute('DELETE FROM accounts WHERE id=?',(key,))
 db.execute('DELETE FROM student_access WHERE roster=?',(ident,))
 db.execute('DELETE FROM roster WHERE id=?',(ident,))


def core_application(env,start,fallback):
 path=env['PATH_INFO'];method=env['REQUEST_METHOD']
 active=identity(env)
 staff=owner_accounts.profile(active['login']) if active else None
 if staff and staff['role']=='external':
  if path.startswith('/admin') or parse_qs(env.get('QUERY_STRING','')).get('student'):
   return p.response(start,'Доступ запрещён','403 Forbidden')
 if path=='/admin/attendance':
  import attendance
  return attendance.journal(env,start,active,staff)
 import academic_ui
 result=academic_ui.route(env,start,active)
 if result is not None:return result
 if not active and path in ('/modules/python','/progress','/python-checks'):
  who=student(env)
  if who:
   with p.database() as db:
    if 'python' not in academic.account_modules(db,who[0]) or not db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:
     return p.response(start,'Модуль недоступен.','404 Not Found')
 owned=owner_accounts.route(env,start)
 if owned is not None:return owned
 grouped=group_overview.route(env,start,active)
 if grouped is not None:return grouped
 timed=exercise_time.route(env,start,active)
 if timed is not None:return timed
 checked=python_checks.route(env,start,active)
 if checked is not None:return checked
 card_action=card_design.route(env,start,active)
 if card_action is not None:return card_action
 settings=admin_settings.route(env,start,active)
 if settings is not None:return settings
 recovered=password_recovery.route(env,start,active)
 if recovered is not None:return recovered
 if path=='/my-progress':return student_profile.progress_page(start,student(env),env.get('QUERY_STRING',''))
 if path=='/profile':return student_profile.application(env,start,student(env))
 extra=courses.dispatch(env,start,active)
 if extra is not None:return extra
 if path=='/admin/export':
  if not active:return p.redirect(start,'/login')
  if method!='GET':return p.response(start,'','405 Method Not Allowed')
  return export_progress(env,start)
 if path.startswith('/admin/student/'):
  if not active:return p.redirect(start,'/login')
  ident=path.removeprefix('/admin/student/')
  if method!='GET' or not ident.isdecimal():return p.response(start,'','404 Not Found')
  return review_module(env,start,int(ident))
 if path=='/activity':
  return p.response(start,'{}',content_type='application/json')
 if path=='/progress':
  if active and method=='POST':return p.response(start,'Только просмотр','403 Forbidden')
  who=student(env)
  if not who:return p.response(start,'Требуется вход','401 Unauthorized')
  if method=='GET':
   with p.database() as db:
    r=db.execute('SELECT completed FROM progress WHERE account_id=?',(who[0],)).fetchone()
    if parse_qs(env.get('QUERY_STRING','')).get('status')==['1']:
     return p.response(start,json.dumps({'account_id':who[0],'revision':admin_settings.revision(db,who[0],'python'),'lesson_policy':lesson_grants.stamp(lesson_grants.state(db,who[0],'python')),'finished':bool(r and r[0]>=total())}),content_type='application/json')
    saved=db.execute('SELECT payload FROM student_work WHERE account_id=?',(who[0],)).fetchone()
    revision=admin_settings.revision(db,who[0],'python')
    unlocked=admin_settings.lesson_access(db,who[0])
   return p.response(start,json.dumps({'unlocked':unlocked,'completed':r[0] if r else 0,'work':json.loads(saved[0]) if saved else None,'revision':revision,'account_id':who[0]}),content_type='application/json')
  if method!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
  try:
   n=int(env.get('CONTENT_LENGTH','0'))
   if not 0<n<=2_000_000:raise ValueError()
   data=json.loads(env['wsgi.input'].read(n));value=data['completed']
   if type(data.get('account_id')) is not int or data['account_id']!=who[0]:return p.response(start,'Аккаунт изменился','403 Forbidden')
   work=data.get('work')
   if work is not None:
    if not isinstance(work,dict):raise ValueError()
    clean={'completed':value,'__revision':work.get('__revision',0)}
    for section in ('drafts','solutions','answers'):
     part=work.get(section,{})
     if not isinstance(part,dict) or len(part)>3000:raise ValueError()
     for key,item in part.items():
      if not isinstance(key,str) or len(key)>200:raise ValueError()
      if not isinstance(item,(str,list)):raise ValueError()
      if isinstance(item,list) and (len(item)>500 or any(not isinstance(v,(str,bool,int,float,type(None))) for v in item)):raise ValueError()
     clean[section]=part
    work=clean
   if type(value) is not int or not 0<=value<=total():raise ValueError()
  except Exception:return p.response(start,'','400 Bad Request')
  now=int(time.time())
  with p.database() as db:
   db.execute("BEGIN IMMEDIATE")
   if 'python' not in academic.account_modules(db,who[0]):return p.response(start,'Модуль недоступен','403 Forbidden')
   revision=admin_settings.revision(db,who[0],"python")
   if (data if "confirm_finish" in data else work or {}).get("__revision",0)!=revision:return p.response(start,"Обновите модуль после сброса прогресса.","409 Conflict")
   old=db.execute("SELECT completed FROM progress WHERE account_id=?",(who[0],)).fetchone()
   previous=old[0] if old else 0
   if previous>=total():return p.response(start,'Завершённая работа доступна только для просмотра.','403 Forbidden',headers=[('X-Module-Finished','1')])
   if not db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]:return p.response(start,'Модуль недоступен.','403 Forbidden')
   rules=lesson_grants.state(db,who[0],'python')
   oldwork=db.execute('SELECT payload FROM student_work WHERE account_id=?',(who[0],)).fetchone()
   before=json.loads(oldwork[0]) if oldwork else None
   checkpoint=finish_step.guard(db,start,who[0],'python',total(),revision,previous,before,rules,data)
   if checkpoint is not None:return checkpoint
   if (value==total())!=(data.get('finish') is True) or (value==total() and work is None):
    return p.response(start,'Завершите модуль кнопкой на последнем уроке.','409 Conflict')
   if (work is not None or value>previous) and rules['lessons']:
    if not lesson_grants.may_save(rules,'python',previous,value,work or {},before):
     return p.response(start,'Урок закрыт преподавателем. Обновите страницу.','422 Unprocessable Entity')
   # A teacher may start the student farther ahead than their contiguous
   # progress. Only advance from the current end of that personal range.
   step=data.get('rangeStep')
   if step is not None:
    if (type(step) is not int or not previous<step<total()-1 or value!=previous
        or work is None or step!=rules['through'] or not lesson_grants.available(rules,step,previous)
        or rules['lessons'].get(step+1) is False):
     return p.response(start,'Доступ к уроку изменился. Обновите страницу.','409 Conflict')
   if value>previous or step is not None:
    index=previous if step is None else step
    problem=exercise_time.practice_error(db,who[0],'python',index,work or {},check_time=False)
    if problem:return exercise_time.response(start,{'error':problem},'422 Unprocessable Entity',[('X-Practice-Gate','1')])
    if (step is None and value!=previous+1) or not admin_settings.completion_evidence(db,who[0],work,index,index+1):
     return p.response(start,'Сначала правильно выполните все задания урока.','422 Unprocessable Entity')
    early=exercise_time.early_submission(db,who[0],'python',index,previous,start)
    if early is not None:return early
   if work is not None:
    work['completed']=max(previous,value)
    work['__exercise_times']=exercise_time.record_changes(db,who[0],'python',before,work)
    if value==total():
     return finish_step.stage(db,start,who[0],'python',total(),revision,work,now)
    db.execute("INSERT INTO student_work VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated",(who[0],json.dumps(work,ensure_ascii=False),now))
   if step is not None:
    db.execute("UPDATE lesson_access SET through_lesson=? WHERE account=? AND course='python' AND through_lesson=?",(step+1,who[0],step))
    db.execute("INSERT INTO learning_events(account_id,lesson,kind,happened,snapshot) VALUES(?,?,'complete',?,?)",
               (who[0],step+1,now,json.dumps(work,ensure_ascii=False)))
    return p.response(start,json.dumps({'completed':previous,'openedIndex':step+1}),content_type='application/json')
   if value>previous:
    event_work=work if work is not None else {'completed':value,'__exercise_times':exercise_time.read(db,who[0],'python')}
    db.executemany("INSERT INTO learning_events(account_id,lesson,kind,happened,snapshot) VALUES(?,?,?,?,?)",[(who[0],i,"complete",now,json.dumps(event_work,ensure_ascii=False)) for i in range(previous+1,value+1)])
    db.execute("INSERT INTO progress VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET completed=excluded.completed,updated=excluded.updated",(who[0],value,now))
  return p.response(start,json.dumps({'completed':max(previous,value),'redirect':'/modules' if value>=total() else None}),content_type='application/json')
 if active and path in ('/','/login','/modules') and method=='GET':return catalog(start)
 if active and path=='/modules/python' and method=='GET':return p.module_page(start,{'name':administrator_profile(active)[0],'group_code':administrator_profile(active)[1],'login':active['login']})
 if path in ('/admin','/admin/module'):
  if not active:return p.redirect(start,'/login')
  if method=='GET':return dashboard(start) if path=='/admin' else editor(start,env.get('QUERY_STRING',''))
  if method!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
  try:
   n=int(env.get('CONTENT_LENGTH','0'))
   if not 0<n<=28_000_000:raise ValueError()
   data=form(env['wsgi.input'].read(n))
   with p.database() as db:
    if data.get('action')=='clear_history':
     sid=data.get('student','');group=data.get('group','')
     if sid:
      if not sid.isdecimal():raise ValueError()
      db.execute('DELETE FROM learning_events WHERE account_id=?',(int(sid),))
     elif group:
      if group not in p.GROUPS:raise ValueError()
      db.execute('DELETE FROM learning_events WHERE account_id IN (SELECT a.id FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?)',(group,))
     else:db.execute('DELETE FROM learning_events')
    elif data.get('action')=='visibility':
     if data.get('visible') not in ('0','1'):raise ValueError()
     db.execute('UPDATE module_settings SET visible=? WHERE id=1',(int(data['visible']),))
    elif data.get('delete_student'):
     delete_student(db,int(data['delete_student']))
    elif data.get('action')=='student':
     name=data.get('name','').strip();group=data.get('group','')
     if not name or len(name)>160 or group not in p.GROUPS:raise ValueError()
     if data.get('id'):
      ident=int(data['id'])
      db.execute('BEGIN IMMEDIATE')
      if academic.role(active) not in academic.GROUP_MANAGERS:return p.response(start,'Доступ запрещён','403 Forbidden')
      academic.move(db,ident,group,active['login'],expected=data.get('expected_group'))
      db.execute('UPDATE roster SET name=?,search_name=? WHERE id=?',(name,p.normalized(name),ident))
     else:db.execute('INSERT INTO roster(group_code,name,search_name) VALUES(?,?,?)',(group,name,p.normalized(name)))
    elif data.get('action')=='meta':
     title=data.get('title','').strip();description=data.get('description','').strip()
     if not title or len(title)>120 or len(description)>2000:raise ValueError()
     db.execute('UPDATE module_meta SET title=?,description=? WHERE id=1',(title,description))
     if 'visible' in data:
      if data['visible'] not in ('0','1'):raise ValueError()
      db.execute('UPDATE module_settings SET visible=? WHERE id=1',(int(data['visible']),))
    else:raise ValueError()
   if data.get('action')=='student' and not data.get('delete_student') and REQUEST_PATH.get()=='/admin/students':
    return p.redirect(start,'/admin/students?'+urlencode({'group':group}))
   return p.redirect(start,path+('?'+env.get('QUERY_STRING','') if env.get('QUERY_STRING') else ''))
  except (ValueError,sqlite3.IntegrityError,OverflowError) as exc:
   msg='Проверьте данные. Возможно, такой студент уже есть в группе.'
   if REQUEST_PATH.get()=='/admin/students':
    if type(exc)==ValueError and str(exc).startswith(('Состав группы','Параллель','В выбранной группе')):msg=str(exc)
    return student_settings(start,msg)
   return dashboard(start,msg) if path=='/admin' else editor(start,env.get('QUERY_STRING',''),msg)
 return fallback(env,start)

SEARCHJS="<script>\n(()=>{\n const input=document.getElementById('student-search'),select=document.getElementById('student-group');\n if(!input||!select)return;\n const groups=[...document.querySelectorAll('details[data-student-group]')];\n const normalize=s=>s.toLocaleLowerCase('ru').replaceAll('ё','е');\n function update(){\n  const terms=normalize(input.value.trim()).split(/\\s+/).filter(Boolean);let total=0;\n  groups.forEach(group=>{\n   let count=0;\n   group.querySelectorAll('form.student').forEach(row=>{\n    const text=normalize(row.querySelector('[name=name]').value+' '+row.querySelector('[name=group]').value+' '+row.querySelector('p').textContent);\n    const match=(!select.value||select.value===group.dataset.studentGroup)&&terms.every(t=>text.includes(t));\n    row.hidden=!match;if(match)count++;\n   });\n   total+=count;group.hidden=count===0;\n   if(terms.length||select.value)group.open=count>0;\n  });\n  document.getElementById('search-count').textContent='Найдено студентов · '+total;\n }\n input.addEventListener('input',update);select.addEventListener('change',update);\n document.getElementById('collapse-groups').onclick=()=>groups.forEach(g=>g.open=false);\n update();\n})();\n</script>"

SEARCHJS=SEARCHJS.replace(" update();\n})();", " const wanted=new URLSearchParams(location.search).get('group');if(wanted&&[...select.options].some(o=>o.value===wanted))select.value=wanted;\n update();\n})();")

DIRECTORY_CSS=lesson_grants.ACTION_STYLE+"""<style>
.student-tools-bar{display:flex;gap:10px;flex-wrap:wrap}
.student-tools-bar a.button{margin:0!important}
@media(max-width:600px){.student-tools-bar a.button{box-sizing:border-box;width:100%;text-align:center;justify-content:center}}
html[data-theme] body.staff-portal .student-row-actions .password-shortcut{order:1}
html[data-theme] body.staff-portal .student-row-actions .student-delete-button{order:3}
@media(max-width:600px){
 html[data-theme] body.staff-portal main.catalog form.student .student-row-actions{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:8px!important;align-items:stretch!important}
 html[data-theme] body.staff-portal main.catalog .student .student-row-actions>:is(a.button,button){min-width:0!important;margin:0!important;width:100%!important;text-align:center!important;padding:8px!important}
 html[data-theme] body.staff-portal .student .student-row-actions>:is(.password-shortcut,.student-save-button){order:0!important;grid-column:1/-1!important}
}
</style>"""
STUDENT_DIRTY_JS="<script>\n(()=>{\ndocument.querySelectorAll('form.student').forEach(form=>{\n const name=form.querySelector('input[name=name]'),group=form.querySelector('select[name=group]'),save=form.querySelector('.student-save-button');\n if(!name||!group||!save)return;\n const originalName=name.value,originalGroup=group.value;\n function update(){const dirty=name.value!==originalName||group.value!==originalGroup;save.hidden=!dirty;save.disabled=!dirty;form.classList.toggle('has-unsaved-changes',dirty);}\n form.addEventListener('input',update);form.addEventListener('change',update);\n form.addEventListener('reset',()=>setTimeout(update,0));\n form.addEventListener('submit',e=>{if(e.submitter?.name==='delete_student')return;if(save.disabled)e.preventDefault();});\n update();\n});\n})();\n</script>"
