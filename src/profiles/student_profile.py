import academic
import html,secrets,sqlite3
from datetime import date
import portal as p

def setup():
 with p.database() as db:db.execute('CREATE TABLE IF NOT EXISTS student_details(account INTEGER PRIMARY KEY,birth TEXT NOT NULL DEFAULT "",phone TEXT NOT NULL DEFAULT "",residence TEXT NOT NULL DEFAULT "")')

def screen(start,account,notice='',error=False):
 with p.database() as db:
  row=db.execute('SELECT a.email,r.name,r.group_code,coalesce(d.birth,"") birth,coalesce(d.phone,"") phone,coalesce(d.residence,"") residence FROM accounts a JOIN roster r ON r.id=a.roster_id LEFT JOIN student_details d ON d.account=a.id WHERE a.id=?',(account,)).fetchone()
 def v(k):return html.escape(row[k],quote=True)
 parts=row["name"].split(maxsplit=1)
 last=html.escape(parts[0] if parts else "",quote=True)
 first=html.escape(parts[1] if len(parts)>1 else "",quote=True)
 body=f'<header class="top"><a href="/modules"><img class="college" src="/college.png" alt="Колледж Царицыно"></a><a class="nav-button" href="/modules">← К модулям</a></header><main class="catalog profile-page"><p class="eyebrow">{v("group_code")} · {academic.badge(row["group_code"])}</p><h1>Личный кабинет</h1><p class="profile-notice {"error" if error else "notice"}" role="status">{html.escape(notice)}</p><p class="hint">ФИО и группа указаны по списку колледжа. Дополнительные данные заполняются по желанию.</p><form method="post"><section class="profile-card"><h2>О себе</h2><div class="profile-name-grid"><label>Имя<input value="{first}" readonly aria-readonly="true"></label><label>Фамилия<input value="{last}" readonly aria-readonly="true"></label></div><label>Группа<input value="{v("group_code")}" readonly aria-readonly="true"></label><label>Дата рождения<input type="date" name="birth" value="{v("birth")}" max="{date.today().isoformat()}"></label><label>Телефон<input type="tel" name="phone" autocomplete="tel" inputmode="numeric" pattern="[0-9]*" maxlength="20" value="{v("phone")}"></label></section><section class="profile-card"><h2>Вход в аккаунт</h2><label>Электронная почта<input type="email" name="email" required autocomplete="email" maxlength="254" value="{v("email")}"></label><label>Текущий пароль<input type="password" name="current" autocomplete="current-password"></label><p class="hint">Введите текущий пароль, чтобы изменить почту или пароль.</p><label>Новый пароль<input type="password" name="password" autocomplete="new-password" maxlength="256"></label><label>Повторите новый пароль<input type="password" name="repeat" autocomplete="new-password" maxlength="256"></label></section><button>Сохранить изменения</button></form></main>'
 return p.response(start,p.page('Личный кабинет',body+p.password_tools+'<script>const phone=document.querySelector("[name=phone]");if(phone)phone.addEventListener("input",()=>{phone.value=phone.value.replace(/[^0-9]/g,"")});</script>'))

def application(env,start,who):
 import courses,re
 if not who:return p.redirect(start,'/login')
 account=who[0]
 if env['REQUEST_METHOD']=='GET':return screen(start,account)
 if env['REQUEST_METHOD']!='POST' or env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
 try:
  d=courses.data(env,12000);birth=d.get('birth','').strip();phone=d.get('phone','').strip();email=d.get('email','').strip().casefold();password=d.get('password','')
  if not re.fullmatch(r'[0-9]{0,20}',phone) or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Проверьте заполненные поля.')
  if birth and date.fromisoformat(birth)>date.today():raise ValueError('Проверьте дату рождения.')
  with p.database() as db:
   row=db.execute('SELECT * FROM accounts WHERE id=?',(account,)).fetchone()
   if email!=row['email'] or password:
    if not secrets.compare_digest(p.password_hash(d.get('current',''),row['salt']),row['password_hash']):raise ValueError('Текущий пароль не подошёл.')
   if password:
    err=p.new_password_error(password,d.get('repeat',''))
    if err:raise ValueError(err)
    if len(password)>256:raise ValueError('Пароль слишком длинный.')
    salt=secrets.token_bytes(16)
    db.execute('UPDATE accounts SET salt=?,password_hash=? WHERE id=?',(salt,p.password_hash(password,salt),account))
    db.execute('DELETE FROM sessions WHERE account_id=? AND token_hash<>?',(account,p.digest(p.get_cookie(env))))
   db.execute('UPDATE accounts SET email=? WHERE id=?',(email,account))
   db.execute('INSERT INTO student_details(account,birth,phone) VALUES(?,?,?) ON CONFLICT(account) DO UPDATE SET birth=excluded.birth,phone=excluded.phone',(account,birth,phone))
  return screen(start,account,'Изменения сохранены.')
 except sqlite3.IntegrityError:return screen(start,account,'Этот адрес почты уже используется.',True)
 except (ValueError,TypeError) as e:return screen(start,account,str(e) or 'Проверьте данные.',True)


def progress_page(start,who,query=''):
 if not who:return p.redirect(start,'/login')
 import management as m,courses,lesson_grants,os_plan,module_media,finish_step,exercise_time
 from urllib.parse import parse_qs
 choice=parse_qs(query).get('course',[''])[0]
 with p.database() as db:
  row=db.execute('SELECT r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE a.id=?',(who[0],)).fetchone()
  saved=db.execute('SELECT completed FROM progress WHERE account_id=?',(who[0],)).fetchone()
  extras=db.execute('SELECT c.*,coalesce(w.completed,0) completed FROM extra_courses c LEFT JOIN extra_work w ON w.course=c.id AND w.account=? WHERE c.visible=1 ORDER BY c.rowid',(who[0],)).fetchall()
  mine=academic.account_modules(db,who[0])
  extras=[c for c in extras if c['id'] in mine]
  show_python='python' in mine and db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
  if choice=='python' and not show_python:return p.redirect(start,'/my-progress')
  title=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
  locked={c['id']:courses.prerequisite_in(db,who[0],c['id']) for c in extras}
  if choice and choice!='python' and choice not in locked:return p.redirect(start,'/my-progress')
  if choice:policy=lesson_grants.state(db,who[0],choice)
  names=m.lesson_names();count=min(len(names),saved[0] if saved else 0)
  waiting={c['id'] for c in extras if not locked[c['id']] and finish_step.pending_card(db,who[0],c['id'],c['lessons'],c['completed'])}
  if show_python and finish_step.pending_card(db,who[0],'python',len(names),count):waiting.add('python')
 percent=round(100*count/len(names)) if names else 0
 head=f'<header class="top student-top"><a href="/modules"><img class="college" src="/college.png" alt="Колледж Царицыно"></a><a class="nav-button" href="/modules">← К модулям</a><a class="nav-button" href="/profile">Личный кабинет</a></header><main class="catalog"><p class="eyebrow">{html.escape(row["name"])} · {row["group_code"]}</p><h1>Мой прогресс</h1>'
 head+='<style>.catalog .progress-overview>div:last-child,.catalog .learning-info{min-width:0;overflow-wrap:anywhere}.catalog .learning-row .eyebrow{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.catalog .plan-note{display:flex;align-items:center;gap:10px;margin:8px 0 0;line-height:1.5}.catalog .plan-note .course-lock-icon{flex-shrink:0}.catalog .lesson-checklist li>span{overflow-wrap:anywhere}.catalog .lesson-system{display:block;font-size:13px;margin-bottom:4px;opacity:.84}@media(max-width:500px){.catalog .lesson-checklist li,.catalog .lesson-checklist li.current{display:grid!important;grid-template-columns:minmax(0,1fr)!important;gap:5px}.catalog .lesson-checklist li small{white-space:normal;text-align:left}}</style>'
 head+='<style>.catalog .lesson-checklist li.locked{opacity:1!important;color:inherit!important;border-bottom-color:#96836a50}.catalog .lesson-checklist .step-no{display:inline-block;font-variant-numeric:tabular-nums;font-weight:700;opacity:.72;margin-right:10px}.catalog .lesson-checklist li.locked small{color:inherit;opacity:.78}.catalog .lesson-checklist .lesson-system{margin-bottom:9px;font-size:14px;font-weight:700;opacity:1}</style>'
 if not choice:
  modules=([{'id':'python','title':title,'completed':count,'total':len(names)}] if show_python else [])+[{'id':c['id'],'title':c['title'],'completed':c['completed'],'total':c['lessons']} for c in extras]
  all_lessons=sum(c['total'] for c in modules);done_lessons=sum(c['total'] if c['id'] in waiting else c['completed'] for c in modules)
  overall=round(100*done_lessons/all_lessons) if all_lessons else 0
  finished=sum(c['completed']>=c['total'] for c in modules)
  active=sum(0<c['completed']<c['total'] or c['id'] in waiting for c in modules)
  out=head+f'<section class="learning-summary"><div class="progress-ring" style="--pct:{overall}%"><strong>{overall}%</strong></div><div><h2>Ваш путь обучения</h2><p>{done_lessons} из {all_lessons} уроков завершено</p><div class="learning-counts"><span><strong>{finished}</strong> завершено</span><span><strong>{active}</strong> в процессе</span><span><strong>{len(modules)}</strong> модулей</span></div></div></section><h2>Прогресс по модулям</h2><p class="hint progress-hint">Выберите модуль для просмотра отдельных уроков.</p><div class="learning-path">'
  for i,c in enumerate(modules,1):
   if c['id'] in waiting:c['completed']=c['total']
   pc=round(100*c['completed']/c['total']) if c['total'] else 0
   state='Завершён' if pc>=100 else 'В процессе' if pc>0 else 'Ещё не начат'
   if c['id'] in waiting:state='Осталось подтвердить завершение'
   if locked.get(c['id']):state='<span class="course-lock-icon" aria-hidden="true"></span>Закрыт · Посмотреть темы'
   out+=f'<a class="learning-row" href="/my-progress?course={c["id"]}"><span class="learning-number">{i:02d}</span><div class="learning-info"><span class="eyebrow">{state}</span><h3>{html.escape(c["title"])}</h3><div class="learning-bar"><progress max="100" value="{pc}"></progress><span>{c["completed"]} из {c["total"]} уроков</span></div></div><strong class="learning-percent">{pc}%</strong><span class="learning-arrow" aria-hidden="true">→</span></a>'
  return p.response(start,p.page('Мой прогресс',out+'</div></main>'))
 link='/modules/python'
 if choice!='python':
  c=next((c for c in extras if c['id']==choice),None)
  if not c:return p.redirect(start,'/my-progress')
  count=c['completed'];title=c['title'];link='/modules/custom/'+choice
  try:
   outline=[lesson['title'] for lesson in os_plan.PLANS[choice]] if choice in os_plan.IDS else courses.lesson_titles(module_media.source_text(courses.source_path(choice)))
  except (OSError,UnicodeError):outline=[]
  names=[courses.title_at(outline,i+1) for i in range(c['lessons'])]
  percent=round(100*count/len(names)) if names else 0
 reason=locked.get(choice)
 available=[i for i in range(len(names)) if not reason and lesson_grants.available(policy,i,count)]
 pending=choice in waiting
 if pending:
  count=len(names);percent=100;available=[]
  action=f'<a class="button" href="{link}">Перейти к завершению</a>'
 elif reason:
  action=f'<p class="plan-note"><span class="course-lock-icon" aria-hidden="true"></span>Модуль откроется после завершения «{html.escape(reason)}». Пока доступен список уроков.</p>'
 elif not available:
  action='<p class="plan-note">Доступ к урокам закрыт преподавателем.</p>'
 else:
  target=count if count in available else next((j for j in available if j>count),available[-1])
  caption='Посмотреть работу' if count>=len(names) else 'Продолжить обучение' if count else 'Перейти к модулю'
  action=f'<a class="button" href="{link}#lesson-{target}">{caption}</a>'
 head+="""
<style>
.catalog ol.lesson-checklist>li:is(.current,.done,.locked){
 display:grid!important;grid-template-columns:20px minmax(0,1fr) auto!important;
 align-items:center;gap:5px 10px;padding:14px 4px!important;text-align:left
}
.catalog ol.lesson-checklist>li>span{grid-column:2;grid-row:1;text-align:left;min-width:0}
.catalog ol.lesson-checklist>li>small{grid-column:3;justify-self:end;color:inherit;opacity:.8}
.catalog ol.lesson-checklist>li::before{grid-column:1;grid-row:1;justify-self:center}
.catalog ol.lesson-checklist>li.locked::before{position:static!important;transform:none}
.catalog ol.lesson-checklist>li.done::before{color:var(--text);font-weight:700}
.catalog ol.lesson-checklist .lesson-format{display:flex;width:fit-content;margin:4px 0 0}
@media(max-width:600px){
 .catalog ol.lesson-checklist>li:is(.current,.done,.locked){grid-template-columns:18px minmax(0,1fr)!important}
 .catalog ol.lesson-checklist>li>small{grid-column:2;justify-self:start}
}
</style>"""
 out=head+f'<a href="/my-progress">← Все модули</a><section class="progress-overview"><div class="progress-ring" style="--pct:{percent}%"><strong>{percent}%</strong></div><div><h2>{html.escape(title)}</h2><p>{count} из {len(names)} уроков завершено</p>{action}</div></section><details class="group" open><summary>Прогресс по урокам</summary><ol class="lesson-checklist">'
 formats=exercise_time.lesson_formats(choice,len(names))
 for i,name in enumerate(names):
  enabled=i in available
  state='Завершён' if i<count else 'Пока закрыт' if not enabled else 'Текущий урок' if i==count else 'Открыт'
  kind=formats[i] if i<len(formats) else None
  note=f'<span class="lesson-format" data-format="{kind}">{exercise_time.FORMAT_LABELS[kind]}</span>' if kind else ''
  item=f'<span class="step-no">{i+1:02d}</span>'+html.escape(name)
  if enabled:item=f'<a href="{link}#lesson-{i}">{item}</a>'
  if choice==os_plan.EXAM and i%5==0:
   item=f'<b class="lesson-system">{html.escape(os_plan.SYSTEMS[os_plan.PLANS[choice][i]["sys"]])}</b>'+item
  out+=f'<li class="{"done" if i<count else "current" if enabled else "locked"}"><span>{item}{note}</span><small>{state}</small></li>'
 if pending:note=f'<a class="button" href="{link}">Завершение модуля →</a>'
 elif count==len(names):note='✓ Модуль завершён'
 else:note='<span class="course-lock-icon" aria-hidden="true"></span> Завершение модуля · После всех заданий'
 footer=f'<div class="plan-note final-row" style="flex-wrap:wrap;padding:16px 8px">{note}<small>Методический материал · Без таймера</small></div>'
 return p.response(start,p.page('Мой прогресс',out+'</ol>'+footer+'</details></main>'))
