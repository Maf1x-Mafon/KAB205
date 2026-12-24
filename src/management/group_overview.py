import academic, linux_checks
import student_faces
"""Read-only group summaries. Dispatch route(env, start, active) from management."""
import html
from urllib.parse import quote, urlencode, parse_qs
import json
import portal as p


def render(start,group,selected=''):
 import management as m,admin_settings,lesson_grants,module_timing
 with p.database() as db:
  manage_lessons=lesson_grants.may_edit(m.ADMIN_CONTEXT.get(),db)
  can_password=admin_settings.can_set_student_password(m.ADMIN_CONTEXT.get(),db,group)
  people=db.execute('SELECT r.id,r.name,a.id account_id,coalesce(sa.blocked,0) blocked FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id LEFT JOIN student_access sa ON sa.roster=r.id WHERE r.group_code=? ORDER BY r.name,r.id',(group,)).fetchall()
  base=db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0]
  visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()[0]
  modules=[('python',base,m.total(),visible)]+[tuple(r) for r in db.execute('SELECT id,title,lessons,visible FROM extra_courses ORDER BY rowid')]
  mine=academic.curriculum(db).get(group,set())
  times=module_timing.completed_group(db,group,m.total())
  modules=[m for m in modules if m[0] in mine]
  progress={(r['account_id'],'python'):r['completed'] for r in db.execute('SELECT pr.account_id,pr.completed FROM progress pr JOIN accounts a ON a.id=pr.account_id JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?',(group,))}
  progress.update({(r['account'],r['course']):r['completed'] for r in db.execute('SELECT w.account,w.course,w.completed FROM extra_work w JOIN accounts a ON a.id=w.account JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?',(group,))})
  saved_work={(r[0],'python') for r in db.execute('SELECT w.account_id FROM student_work w JOIN accounts a ON a.id=w.account_id JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?',(group,))}
  saved_work.update({(r[0],r[1]) for r in db.execute('SELECT w.account,w.course,CASE WHEN w.course=? THEN w.payload END FROM extra_work w JOIN accounts a ON a.id=w.account JOIN roster r ON r.id=a.roster_id WHERE r.group_code=?',(academic.LINUX,group)) if r[1]!=academic.LINUX or linux_checks.has_work(r[2])})
 registered=sum(r['account_id'] is not None for r in people)
 blocked=sum(bool(r['blocked']) for r in people)
 out=m.navbar()+lesson_grants.ACTION_STYLE+'<style>.compact-student li:has(.lesson-access-link){display:flex;flex-wrap:wrap;align-items:center;gap:10px}.compact-student li:has(.lesson-access-link)>strong{flex:1 1 200px;min-width:0;overflow-wrap:anywhere}.compact-student :is(.password-shortcut,.lesson-access-link){font-size:15px;min-height:44px;white-space:normal} .compact-student .summary-actions{display:flex;gap:8px;align-items:stretch;flex-wrap:wrap;margin:12px 0}.compact-student .summary-actions a{display:inline-flex!important;justify-content:center;align-items:center;text-align:center;min-height:44px;margin:0!important}@media(max-width:600px){.compact-student .summary-actions>a{width:100%}}</style>'+f'<main class="catalog group-report"><a class="button group-back" href="/admin">← Управление</a><h1>Сводка группы {html.escape(group)}</h1><p>{academic.badge(group)}</p><p>Ученики: {len(people)} · Аутентифицированы: {registered} · Заблокированы: {blocked}</p><p>Прогресс показан по всем модулям группы.</p><div class="group-filter"><label for="group-query">Поиск по ФИО</label><input id="group-query" type="search" placeholder="Введите фамилию, имя или отчество" autocomplete="off"><button type="button" class="secondary" id="clear-query">Сбросить</button><span id="group-matches" role="status"></span></div><section class="profile-card"><h2>Завершение модулей</h2>'
 for ident,title,lessons,published in modules:
  count=sum(r['account_id'] is not None and lessons>0 and progress.get((r['account_id'],ident),0)>=lessons for r in people)
  analytics='/admin/module' if ident=='python' else '/admin/courses/'+quote(ident,safe='')
  out+=f'<div class="group-course-line cohort-module"><strong>{html.escape(title)}</strong>'+(' <span class="module-hidden-label">Скрыт от студентов</span>' if not published else '')+f'<span>Завершили {count} из {len(people)} учеников</span><progress max="{max(len(people),1)}" value="{count}"></progress><a href="{html.escape(analytics+"?"+urlencode({"group":group}),quote=True)}">Аналитика модуля</a>'
  if published and manage_lessons:
   out+=f'<a class="button secondary group-lesson-link" href="?course={quote(ident)}#lesson-access">Доступ для группы</a>'
  out+='</div>'
 out+='''</section><style>
/* Keep the two actions in separate grid cells, including at tablet widths. */
.catalog .group-course-line.cohort-module>a{
 display:inline-flex!important;align-items:center;justify-content:center;box-sizing:border-box;
 min-height:44px;width:100%;margin:0;padding:9px 10px!important;text-align:center;
 font-size:14px;line-height:1.35;white-space:normal!important;overflow-wrap:anywhere}
.catalog .cohort-module>strong{min-width:0;overflow-wrap:anywhere}
@media(min-width:768px){
 .catalog .group-course-line.cohort-module{grid-template-columns:minmax(0,1fr) 160px 174px;gap:8px 14px}
 .catalog .group-course-line.cohort-module>strong{grid-area:1/1/3/2}
 .catalog .group-course-line.cohort-module>span:not(.module-hidden-label){grid-area:1/2;align-self:end}
 .catalog .group-course-line.cohort-module>progress{grid-area:2/2;align-self:start}
 .catalog .group-course-line.cohort-module>a{grid-area:1/3/3/4}
 .catalog .group-course-line.cohort-module:has(.group-lesson-link)>a{grid-area:1/3}
 .catalog .group-course-line.cohort-module>a.group-lesson-link{grid-area:2/3}
}
@media(min-width:1100px){
 .catalog .group-course-line.cohort-module:has(.group-lesson-link){grid-template-columns:minmax(0,1fr) 170px 172px 172px}
 .catalog .group-course-line.cohort-module:has(.group-lesson-link)>a{grid-area:1/3/3/4}
 .catalog .group-course-line.cohort-module:has(.group-lesson-link)>a.group-lesson-link{grid-area:1/4/3/5}
}
#lesson-access{margin-block:18px}
.group-report>.profile-card,.group-report>.group-students-compact{width:100%;max-width:none;box-sizing:border-box}
.group-filter{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px 12px;align-items:center;margin:20px 0}
.group-filter label,.group-filter span{grid-column:1/-1}
.group-filter input,.group-filter button{box-sizing:border-box;min-width:0;min-height:46px;margin:0}
.group-filter input{width:100%;font-size:16px}
.group-filter span:empty,.group-report .compact-student[hidden],.group-report.searching>.profile-card{display:none!important}
@media(max-width:520px){.group-filter{grid-template-columns:minmax(0,1fr)}}
</style>'''
 if manage_lessons and selected in {m[0] for m in modules if m[3]}:
  out+=lesson_grants.panel(None,None,selected,group)
 if manage_lessons:
  import module_policy
  out+=module_policy.link(group)
 out+='<section class="group-students-compact"><h2>Прогресс учеников</h2>'
 if not people:out+='<p>В группе пока нет учеников.</p>'
 for person in people:
  account=person['account_id']
  state='Не зарегистрирован' if account is None else 'Зарегистрирован'
  if person['blocked']:state+=' · Доступ заблокирован'
  total_lessons=sum(max(0,item[2]) for item in modules)
  completed_lessons=sum(max(0,min(progress.get((account,item[0]),0),item[2])) for item in modules)
  out+=f'<details class="compact-student"><summary>{student_faces.face(account)}<span class="student-summary-name"><strong>{html.escape(person["name"])}</strong><br>{student_faces.status(account)}{'<span class="access-blocked"> · Доступ заблокирован</span>' if person['blocked'] else ''}</span><span class="student-overall">{completed_lessons}/{total_lessons} уроков</span></summary><p class="summary-actions"><a class="summary-button" href="/admin/student-settings/{person["id"]}">Доступ ученика</a> {admin_settings.password_link(person["id"],account,can_password)}</p><ul>' 
  for ident,title,lessons,published in modules:
   done=max(0,min(progress.get((account,ident),0),lessons))
   elapsed=times.get((account,ident))
   duration=f'<br>Пройден за {elapsed} с учётом перерывов' if elapsed else ''
   out+=f'<li><strong>{html.escape(title)}</strong><span class="student-work-count">{done} из {lessons} уроков{duration}</span>'
   if account is not None and (account,ident) in saved_work:
    work='/admin/student/'+str(account) if ident=='python' else '/modules/custom/'+quote(ident,safe='')+'?'+urlencode({'student':account})
    out+=f'<a class="student-work-button" href="{html.escape(work,quote=True)}">Открыть работу</a>'
   else:out+='<span class="student-work-button is-unavailable" aria-disabled="true">Работа отсутствует</span>'
   if published and account is not None:out+=lesson_grants.link(person['id'],ident)
   out+='</li>'
  out+='</ul></details>'
 out+=r'''<script>
(()=>{
 const input=document.getElementById('group-query'),report=input.closest('main');
 const normalize=s=>s.toLowerCase().replace(/ё/g,'е').trim();
 const rows=Array.from(report.querySelectorAll('details.compact-student'),el=>[el,normalize(el.querySelector('.student-summary-name strong').textContent)]);
 function filter(){
   const terms=normalize(input.value).split(/\s+/).filter(Boolean);
   let count=0;
   for(const [el,name] of rows){
     el.hidden=!terms.every(word=>name.includes(word));
     if(!el.hidden) count++;
   }
   report.classList.toggle('searching',terms.length>0);
   document.getElementById('group-matches').textContent=terms.length?(count?'Найдено '+count+' из '+rows.length:'Никого не найдено'):'';
 }
 input.oninput=filter;
 document.getElementById('clear-query').onclick=()=>{input.value='';filter();input.focus()};
 filter();
})();
</script>'''
 return p.response(start,p.page('Сводка группы '+group,out+'</section></main>'))


def group_code(path):
 group=path.removeprefix('/admin/groups/')
 if group not in p.GROUPS:
  try:group=group.encode('latin-1').decode('utf-8')
  except UnicodeError:pass
 return group


def route(env,start,active):
 path=env['PATH_INFO']
 if not path.startswith('/admin/groups/'):return None
 if not active:return p.response(start,'Требуется вход администратора.','403 Forbidden')
 group=group_code(path)
 if group not in p.GROUPS:return p.response(start,'Группа не найдена.','404 Not Found')
 if env['REQUEST_METHOD']=='POST':
  if env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
  import courses,lesson_grants
  try:
   data=courses.data(env,4096)
   with p.database() as db:
    db.execute('BEGIN IMMEDIATE')
    policy=lesson_grants.change(db,active,None,data,group)
   return p.response(start,json.dumps(policy),content_type='application/json')
  except PermissionError:return p.response(start,'Доступ запрещён','403 Forbidden')
  except (ValueError,TypeError,KeyError,AttributeError):return p.response(start,'Проверьте урок и группу.','400 Bad Request')
 if env['REQUEST_METHOD']!='GET':return p.response(start,'','405 Method Not Allowed',headers=[('Allow','GET, POST')])
 return render(start,group,parse_qs(env.get('QUERY_STRING','')).get('course',[''])[0])
