"""Lesson availability. A specific student rule takes priority over the group.
A rule affects access only. Progress, completion and work revisions are separate.
"""
from html import escape
from urllib.parse import quote
from functools import lru_cache
import hashlib
import json
import re
import time
import academic
import portal as p


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS student_module_unlocks(
        account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        course TEXT NOT NULL REFERENCES extra_courses(id) ON DELETE CASCADE,
        PRIMARY KEY(account,course))""")
    db.execute("""CREATE TABLE IF NOT EXISTS cohort_module_unlocks(
        cohort TEXT NOT NULL REFERENCES cohorts(code) ON UPDATE CASCADE ON DELETE CASCADE,
        course TEXT NOT NULL REFERENCES extra_courses(id) ON DELETE CASCADE,
        PRIMARY KEY(cohort,course))""")
    db.execute("""CREATE TABLE IF NOT EXISTS opened_lessons(
        account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        course TEXT NOT NULL REFERENCES extra_courses(id) ON DELETE CASCADE,
        lesson INTEGER NOT NULL CHECK(lesson>=0),
        allowed INTEGER NOT NULL DEFAULT 1 CHECK(allowed IN(0,1)),
        PRIMARY KEY(account,course,lesson))""")
    if 'allowed' not in {r[1] for r in db.execute('PRAGMA table_info(opened_lessons)')}:
        db.execute('ALTER TABLE opened_lessons ADD COLUMN allowed INTEGER NOT NULL DEFAULT 1 CHECK(allowed IN(0,1))')
    db.execute("""CREATE TABLE IF NOT EXISTS cohort_lesson_rules(
        cohort TEXT NOT NULL REFERENCES cohorts(code) ON UPDATE CASCADE ON DELETE CASCADE,
        course TEXT NOT NULL,lesson INTEGER NOT NULL CHECK(lesson>=0),
        allowed INTEGER NOT NULL CHECK(allowed IN(0,1)), PRIMARY KEY(cohort,course,lesson))""")


def forced(db,account,course):
    """Bypass prerequisites only for a published course of the current curriculum."""
    if not account or course=='python':return False
    return db.execute("""SELECT 1 FROM accounts a JOIN roster r ON r.id=a.roster_id
        JOIN cohorts c ON c.code=r.group_code JOIN subjects s ON s.track=c.track AND s.year=c.year
        JOIN syllabus m ON m.subject=s.id JOIN extra_courses e ON e.id=m.module
        WHERE a.id=? AND m.module=? AND e.visible=1 AND e.lessons>0 AND
        (EXISTS(SELECT 1 FROM student_module_unlocks WHERE account=a.id AND course=m.module)
        OR EXISTS(SELECT 1 FROM cohort_module_unlocks WHERE cohort=r.group_code AND course=m.module))
        LIMIT 1""",(account,course)).fetchone() is not None


def state(db,account,course,group=None):
    if account is not None:
        row=db.execute("""SELECT r.group_code,coalesce(l.through_lesson,-1)
            FROM accounts a JOIN roster r ON a.roster_id=r.id
            LEFT JOIN lesson_access l ON a.id=l.account AND l.course=? WHERE a.id=?""",(course,account)).fetchone()
        group,through=row if row else (None,-1)
    else:
        through=-1
    common={i:bool(flag) for i,flag in db.execute(
        'SELECT lesson,allowed FROM cohort_lesson_rules WHERE cohort=? AND course=?',(group,course))}
    personal={}
    if account is not None:
        if course=='python':
            rules=db.execute('SELECT lesson,allowed FROM lesson_overrides WHERE account=?',(account,))
        else:
            rules=db.execute('SELECT lesson,allowed FROM opened_lessons WHERE account=? AND course=?',(account,course))
        personal={i:bool(flag) for i,flag in rules}
    # A range is a personal grant, including when a group default is closed.
    # A personal range replaces earlier grants. Keep explicit closures
    # beyond its end and let normal progress advance as lessons are completed.
    inherited={i:v for i,v in common.items() if through<0 or i<=through or not v}
    values={**inherited,**{n:True for n in range(through+1)},**personal}
    result={'through':through,'lessons':values,'group':common,'personal':personal}
    result['cohortOpen']=bool(group and db.execute('SELECT 1 FROM cohort_module_unlocks WHERE cohort=? AND course=?',(group,course)).fetchone())
    result['studentOpen']=bool(account and db.execute('SELECT 1 FROM student_module_unlocks WHERE account=? AND course=?',(account,course)).fetchone())
    if account is not None and course!='python':
        import courses
        reason=courses.required_before(db,account,course)
        result['restricted']=bool(reason)
        result['strict']=course in courses.os_lab.IDS
    return result


def stamp(policy):
    data=json.dumps([policy['lessons'],bool(policy.get('restricted'))],sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()[:16]


def available(policy,index,done=-1):
    return index>=0 and policy['lessons'].get(index,index<=policy['through'] or
                                    (not policy.get('restricted') and index<=done))


def any_open(policy,done,size):
    return any(available(policy,i,done) for i in range(size))


def published(db,account,group=None):
    import management
    mine=academic.account_modules(db,account) if account is not None else academic.curriculum(db).get(group,set())
    result={}
    if 'python' in mine and db.execute("SELECT visible FROM module_settings WHERE id=1").fetchone()[0]:
        name=db.execute("SELECT title FROM module_meta WHERE id=1").fetchone()[0]
        result['python']=(name,management.total())
    for key,title,n in db.execute("SELECT id,title,lessons FROM extra_courses WHERE visible=1 AND lessons>0 ORDER BY rowid"):
        if key in mine:
            result[key]=(title,n)
    return result


def may_edit(active,db):
    import owner_accounts
    staff=owner_accounts.profile(active['login'],db) if active else None
    return bool(staff and not staff['disabled'] and staff['role'] in ('owner','admin','teacher'))


def change(db,active,account,data,group=None):
    if not may_edit(active,db) or (not account and not group):
        raise PermissionError
    course=data.get('course','python')
    op=data['action']
    if course not in (options:=published(db,account,group)):
        raise PermissionError
    if group is not None:
        if account is not None or data.get('cohort')!=group or 'account' in data:
            raise PermissionError
        table,where,identity='cohort_lesson_rules','cohort=? AND course=?',(group,course)
    else:
        if str(account)!=data.get('account') or 'cohort' in data:
            raise ValueError('У студента изменилась учётная запись. Обновите страницу.')
        if ('expected_group' in data or op in ('module_unlock','module_auto')) and data.get('expected_group')!=db.execute(
                'SELECT r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id WHERE a.id=?',(account,)).fetchone()[0]:
            raise ValueError('Студент сменил группу. Обновите страницу.')
        if course=='python':
            table,where,identity='lesson_overrides','account=?',(account,)
        else:
            table,where,identity='opened_lessons','account=? AND course=?',(account,course)
    # Column names only come from the three fixed branches above.
    keys='cohort,course' if group is not None else 'account' if course=='python' else 'account,course'
    marks=','.join('?' for _ in identity)
    insert=(f'INSERT INTO {table}({keys},lesson,allowed) VALUES({marks},?,?) '
            f'ON CONFLICT({keys},lesson) DO UPDATE SET allowed=excluded.allowed')
    index=None
    if op not in ('lesson_access_close','module_unlock','module_auto'):
        index=int(data.get('through_lesson' if op=='lesson_access' else 'lesson','-1'))
        if not 0<=index<options[course][1]:
            raise ValueError
    if op in ('module_unlock','module_auto'):
        if course=='python':raise ValueError('Первый модуль доступен сразу.')
        target='cohort_module_unlocks' if group is not None else 'student_module_unlocks'
        if op=='module_unlock':
            db.execute(f'INSERT OR IGNORE INTO {target} VALUES(?,?)',identity)
        else:
            db.execute(f'DELETE FROM {target} WHERE {where}',identity)
    elif op=='lesson_toggle':
        flag=int(data.get('allowed','-1'))
        if flag not in (0,1):raise ValueError
        db.execute(insert,(*identity,index,flag))
    elif op=='lesson_auto':
        db.execute(f'DELETE FROM {table} WHERE {where} AND lesson=?',(*identity,index))
    elif op=='lesson_access':
        # Replace the prefix atomically, removing stale one-off openings above it.
        db.execute(f'DELETE FROM {table} WHERE {where} AND lesson>? AND allowed=1',(*identity,index))
        if group is not None:
            db.executemany(insert,((*identity,i,1) for i in range(index+1)))
        else:
            db.execute("""INSERT INTO lesson_access VALUES(?,?,?) ON CONFLICT(account,course)
                        DO UPDATE SET through_lesson=excluded.through_lesson""",(account,course,index))
            db.execute(f'DELETE FROM {table} WHERE {where} AND lesson<=?',(*identity,index))
    elif op=='lesson_access_close':
        if group is None:
            db.execute("DELETE FROM lesson_access WHERE account=? AND course=?",(account,course))
        db.execute(f'DELETE FROM {table} WHERE {where}',identity)
    else:raise ValueError
    event={'course':course,'lesson':index+1 if index is not None else None}
    if group is not None:event['cohort']=group
    else:event['account']=account
    if op=='lesson_toggle':event['allowed']=bool(flag)
    db.execute("INSERT INTO command_audit(actor,action,target,created) VALUES(?,?,?,?)",
               (active['login'],op,json.dumps(event),int(time.time())))
    return state(db,account,course,group)


def link(roster, course, text='Доступ к урокам'):
    return (f'<a class="button secondary lesson-access-link" '
            f'href="/admin/student-settings/{int(roster)}?course={escape(course,quote=True)}#lesson-access">'
            f'{escape(text)}</a>')


@lru_cache(maxsize=32)
def _names(course,path,mtime,size):
    import management,module_media
    from lesson_titles import lesson_titles
    return management.lesson_names() if course=='python' else lesson_titles(module_media.prepared(path)[0])


def names(course):
    import courses,os_plan
    if course in os_plan.IDS:
        import course_editor
        return [lesson['title'] for lesson in course_editor.plan(course)]
    path=p.MODULE_PATH if course=='python' else courses.source_path(course)
    try:
        stat=path.stat()
        return _names(course,path,stat.st_mtime_ns,stat.st_size)
    except (OSError,UnicodeError):
        return []


def panel(roster,account,selected,group=None):
    import courses,os_plan
    from lesson_titles import title_at
    scope=group is not None
    with p.database() as db:
        mods=published(db,account,group)
        if not mods:
            return '<section class="profile-card" id="lesson-access"><h2>Доступ к урокам</h2><p>Для этой группы пока нет опубликованных модулей.</p></section>'
        if not scope and selected not in mods:
            selected=next((k for k in mods if forced(db,account,k) or courses.required_before(db,account,k)),None)
        course=selected if selected in mods else next(iter(mods))
        can_skip=course!='python' and (course in os_plan.IDS or academic.number(db,course)>1)
        _,size=mods[course]
        policy=state(db,account,course,group)
        done=0
        if not scope:
            student_group=db.execute('SELECT group_code FROM roster WHERE id=?',(roster,)).fetchone()[0]
            progress=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone() if course=='python' else db.execute(
                'SELECT completed FROM extra_work WHERE course=? AND account=?',(course,account)).fetchone()
            done=progress[0] if progress else 0
    titles=names(course)
    tabs=''.join(f'<a href="?course={escape(k,quote=True)}#lesson-access"'+
                 (' aria-current="page"' if k==course else '')+'>'+escape(v[0])+'</a>' for k,v in mods.items())
    items=''.join(f'<option value="{i}">{i+1}. {escape(title_at(titles,i+1))}</option>' for i in range(size))
    if scope:
        path='/admin/groups/'+quote(group,safe='')
        identity=f'<input type="hidden" name="cohort" value="{escape(group,quote=True)}">'
        heading='Доступ для группы '+escape(group)
        notice='Правила действуют и после новой регистрации. Личные исключения студента имеют приоритет.'
    else:
        path='/admin/student-settings/'+str(int(roster))
        identity=f'<input type="hidden" name="account" value="{int(account)}">'
        identity+=f'<input type="hidden" name="expected_group" value="{escape(student_group,quote=True)}">'
        heading='Модули и уроки'
        notice='Личные правила уроков имеют приоритет над групповыми.'
    module_action='<button type="submit" value="module_unlock" data-unlock>Открыть модуль</button>' if can_skip else ''
    return f'''<section id="lesson-access" class="profile-card">
      <h2>{heading}</h2><div class="grant-tabs">{tabs}</div>
      <form method="post" action="{path}">
        <input type="hidden" name="course" value="{escape(course,quote=True)}">
        {identity}
        <div class="module-rule">
          <div><strong data-module-state></strong><small data-module-hint></small></div>
          {module_action}
        </div>
        <output class="module-receipt" role="status" aria-live="polite"></output>
        <label>Урок<select name="lesson" data-searchable="true">{items}</select></label>
        <div class="grant-info"><p data-current></p><span data-summary></span></div>
        <div class="grant-actions">
          <button type="submit" value="lesson_toggle" data-grant="1">Открыть урок</button>
          <button type="submit" value="lesson_toggle" data-grant="0" class="secondary">Закрыть урок</button>
          <button type="submit" value="lesson_auto" class="secondary">Снять исключение</button>
        </div>
        <div class="grant-actions grant-range">
          <button type="submit" class="secondary" value="lesson_access">Открыть до выбранного</button>
          <button type="submit" class="secondary" value="lesson_access_close">Сбросить правила уроков</button>
        </div>
        <small>{notice} «Открыть до выбранного» заменяет старый диапазон. Работы и прогресс сохраняются.</small>
        <output class="lesson-receipt" role="status" aria-live="polite"></output>
      </form></section>''' + STYLE + SCRIPT.replace('POLICY',json.dumps(policy)).replace('COMPLETED',str(int(done)))


STYLE="""<style>
#lesson-access{scroll-margin:85px 0 0;overflow-wrap:anywhere;min-width:0}
#lesson-access :is(form,label){display:grid;grid-template-columns:minmax(0,1fr);gap:10px;min-width:0;margin:0}
#lesson-access .grant-tabs,#lesson-access .grant-actions{display:flex;flex-wrap:wrap;gap:8px}
#lesson-access .grant-tabs a{display:flex;align-items:center;padding:9px 14px;min-height:44px;border:1px solid #aa874c80;color:inherit;text-decoration:none;border-radius:12px;line-height:1.35;font-weight:600}
#lesson-access .grant-tabs [aria-current]{background:#efa82020;border-color:#db9312}
#lesson-access :is(button,select,.portal-select,.portal-select-options [role=option],.portal-select-trigger){margin:0;min-height:44px;min-width:0;max-width:100%;height:auto;white-space:normal!important;overflow-wrap:anywhere;line-height:1.35}
#lesson-access .grant-tabs{margin-bottom:14px}
#lesson-access .module-rule{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;border:1px solid #bb8a3659;border-radius:14px;background:#dfa22c0d;padding:15px}
#lesson-access .module-rule>div{flex:1 1 220px;min-width:0}
#lesson-access .module-rule small{display:block;margin-top:5px;line-height:1.45;opacity:.86}
#lesson-access .module-rule button{padding:11px 16px;font-weight:700;flex:0 1 auto}
#lesson-access .module-rule button[value=module_auto]{background:transparent!important;color:inherit!important;border:1px solid #ab864e!important}
#lesson-access .module-rule button:disabled{opacity:.6;cursor:progress}
#lesson-access .grant-tabs a{min-width:0;max-width:100%;overflow-wrap:anywhere}
@media(max-width:600px){#lesson-access .module-rule button{width:100%}}
#lesson-access .grant-actions button[value=lesson_access]{background:transparent!important;border:1px solid #bc883d!important;color:inherit!important}
#lesson-access .grant-actions button[value=lesson_access]:hover{background:#e8a22326!important}
#lesson-access form .portal-select-trigger{padding-right:44px!important;text-align:left!important}
#lesson-access [data-current]{margin:0 0 6px;font-weight:600}
#lesson-access .grant-info{padding:12px 15px;border-radius:12px;background:#a3834310;border:1px solid #aa874c44}
#lesson-access .grant-info p:only-child,#lesson-access .grant-info:not(:has([data-summary]:not(:empty))) p{margin:0}
#lesson-access [data-summary]{display:block;font-size:.92em;line-height:1.55;opacity:.85}
#lesson-access [data-state=closed]{color:#ba4435}html[data-theme=dark] #lesson-access [data-state=closed]{color:#ff9684}
#lesson-access [data-state=open]{color:#207553}html[data-theme=dark] #lesson-access [data-state=open]{color:#69d7ac}
#lesson-access .grant-actions [data-grant="0"]{color:#fff!important;background:#b33d2c!important;border:1px solid #b33d2c!important}
#lesson-access .grant-actions button:disabled{opacity:.52!important;cursor:default}
#lesson-access .grant-actions button{flex:1 1 152px;padding:10px 12px!important}
#lesson-access .grant-range{margin-top:5px;border-top:1px solid #aa874c55;padding-top:14px}
#lesson-access .grant-range button{flex-basis:210px}
#lesson-access output:empty{display:none}
#lesson-access output{border:1px solid #328961;border-radius:12px;padding:12px;background:#1a945115}
#lesson-access output[data-error]{border-color:#d6634b;background:#de50301a}
@media(max-width:600px){#lesson-access :is(.grant-actions button,.grant-tabs a){width:100%;justify-content:center;text-align:center}}
</style>"""

SCRIPT="""<script>
(()=>{
 const form=document.querySelector('#lesson-access form'),select=form.elements.lesson;
 const [open,close,auto,through,reset]=form.querySelectorAll('.grant-actions button');
 const lessonNote=form.querySelector('.lesson-receipt'),moduleNote=form.querySelector('.module-receipt'),count=COMPLETED,cohort=form.elements.cohort?.value;
 const unlock=form.querySelector('[data-unlock]'),status=form.querySelector('[data-module-state]'),hint=form.querySelector('[data-module-hint]');
 let policy=POLICY,busy=false;
 function draw(){
  const own=cohort?policy.cohortOpen:policy.studentOpen;
  const granted=own||policy.cohortOpen;
  if(unlock){
   unlock.disabled=busy;
   unlock.value=own?'module_auto':'module_unlock';
   unlock.textContent=own?(!cohort&&policy.cohortOpen?'Снять личное открытие':'Вернуть обычный порядок'):(!cohort&&granted?'Закрепить за студентом':'Открыть модуль');
  }
  const blocked=policy.restricted&&(policy.strict||!Object.values(policy.lessons).includes(true));
  status.dataset.state=granted?'open':blocked?'closed':'auto';
  status.textContent=own?(cohort?'Модуль открыт для группы':'Модуль открыт для студента'):granted?'Открыт по правилу группы':blocked?'Модуль закрыт':policy.restricted?'Доступны отдельные уроки':cohort?'По прогрессу каждого студента':'Модуль доступен по порядку';
  hint.textContent=!unlock?'Первый модуль доступен сразу.':granted?(!cohort&&policy.cohortOpen?'Группа уже получила доступ. Личное открытие сохранится после отмены группового.':'Предыдущие модули можно пройти позже. Порядок уроков сохранён.'):blocked?'Можно начать этот модуль до завершения предыдущих. Уроки открываются по порядку.':'Открытие снимает требование пройти предыдущие модули. Порядок уроков сохраняется.';
  const n=+select.value, rules=cohort?policy.group:policy.personal;
  const manual=rules[n],effective=policy.lessons[n];
  if(unlock&&policy.lessons[select.options.length-1]===true)
   hint.textContent='Есть отдельное разрешение на последний урок. Для последовательного прохождения проверьте правила уроков.';
  const normal=!policy.restricted&&n<=count;
  open.disabled=busy||manual===true||(blocked&&policy.strict);
  close.disabled=busy||manual===false;
  auto.disabled=busy||manual===undefined;
  through.disabled=busy||(blocked&&policy.strict);
  reset.disabled=busy||(policy.through<0&&!Object.keys(rules).length);
  select.disabled=busy;
  const explicit=effective!==undefined;
  const mode=blocked?'closed':explicit?(effective?'open':'closed'):cohort?'auto':normal?'open':'closed';
  const label=mode==='open'?'Открыт':mode==='closed'?'Закрыт':'По прогрессу каждого студента';
  const reason=blocked?'сначала откройте модуль':manual!==undefined?(cohort?'для группы':'личное правило'):n<=policy.through?'открыт диапазон':
   explicit?'правило группы':cohort?'':policy.restricted?'предыдущий модуль не завершён':n<count?'пройден':n===count?'текущий урок':'по порядку прохождения';
  const current=form.querySelector('[data-current]');
  current.dataset.state=mode;
  current.textContent='Урок '+(n+1)+' · '+label+(reason?' · '+reason:'');
  const list=flag=>Object.keys(policy.lessons).filter(k=>policy.lessons[k]===flag).map(k=>Number(k)+1);
  const a=list(true),b=list(false);
  const total=blocked?0:Array.from(select.options,(_,i)=>policy.lessons[i]??(!policy.restricted&&i<=count)).filter(Boolean).length;
  form.querySelector('[data-summary]').textContent=[cohort?'':'Доступно студенту — '+total+' из '+select.options.length,a.length?'Открыты вручную — '+a.join(', '):'',b.length?'Закрыты вручную — '+b.join(', '):''].filter(Boolean).join('. ');
 }
 select.value=String(cohort?0:Math.min(count,select.options.length-1));
 select.addEventListener('change',()=>{lessonNote.textContent='';draw()});draw();
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(busy)return;
  const button=e.submitter,n=+select.value;
  if(!button||button.disabled)return;
  const action=button.value;
  const isModule=button===unlock,note=isModule?moduleNote:lessonNote;
  const verb=isModule?button.textContent+' «'+document.querySelector('#lesson-access [aria-current]').textContent+'»':action==='lesson_access_close'?'Сбросить правила уроков':action==='lesson_access'?'Открыть уроки с 1 по '+(n+1):
    action==='lesson_auto'?'Снять исключение с урока '+(n+1):(button.dataset.grant==='1'?'Открыть':'Закрыть')+' урок '+(n+1);
  const last=select.options.length-1;
  const opensLast=(action==='lesson_access'||action==='lesson_toggle'&&button.dataset.grant==='1')&&n===last;
  const previous=action==='module_unlock'&&policy.lessons[last]===true;
  const caution=opensLast||previous?' Внимание! Студент сможет сразу перейти к последнему уроку.':'';
  if((cohort||isModule||opensLast||action==='lesson_access_close')&&!confirm(verb+(cohort?' для группы '+cohort:' для студента')+'?'+caution+' Работы и прогресс сохранятся.'))return;
  const body=new URLSearchParams(new FormData(form));
  body.set('action',action);body.set('through_lesson',String(n));
  if(action==='lesson_toggle')body.set('allowed',button.dataset.grant);
  busy=true;draw();lessonNote.textContent=moduleNote.textContent='';delete note.dataset.error;note.textContent='Сохраняем…';
  try{
   const r=await fetch(form.action,{method:'POST',headers:{Accept:'application/json'},body});
   if(!r.ok||r.redirected)throw Error();
   policy=await r.json();
   note.textContent=action==='module_unlock'?'Модуль открыт. Работы и прогресс сохранены.':action==='module_auto'?'Исключение для модуля снято.':action==='lesson_access_close'?'Правила уроков сброшены.':action==='lesson_access'?'Открыты уроки по '+(n+1)+' включительно.':
      action==='lesson_auto'?'Исключение снято.':'Урок '+(n+1)+(button.dataset.grant==='1'?' открыт.':' закрыт.');
  }catch{note.dataset.error='';note.textContent='Не удалось подтвердить изменение. Обновите страницу и проверьте доступ.'}
  finally{busy=false;draw()}
 });
})();
</script>"""


ACTION_STYLE="""<style>
html[data-theme] body.staff-portal :is(.student-row-actions,.compact-student,.acad-people,.analytics-actions) :is(.lesson-access-link,.password-shortcut){background:#b0833915!important;color:var(--text,inherit)!important;border:1px solid #b88b49!important;box-shadow:none!important;text-align:center!important}
</style>"""

def preview_menu(path,names,total):
    if not total:return ''
    tiles=[]
    for i in range(total):
        label=names[i] if i<len(names) and names[i] else f'Урок {i+1}'
        tiles.append(f'<a href="{escape(path,quote=True)}#lesson-{i}"><b>{i+1}</b><span>{escape(label)}</span></a>')
    return ('<details class="lesson-picker"><summary class="button">Посмотреть урок</summary>'
            '<div class="lesson-picker-list">'+''.join(tiles)+'</div></details>')

def review_link(path,number):
    if number<1:return ''
    return (f'<div class="lesson-view-action"><a class="lesson-view-button" href="{escape(path,quote=True)}#lesson-{number-1}" '
            f'aria-label="Посмотреть урок {number} с работой студента">Посмотреть урок</a></div>')

ANALYTICS_STYLE=ACTION_STYLE+"""<style>
.analytics .lesson-picker{margin:12px 0 20px;min-width:0}
.analytics .lesson-picker summary.button,.analytics .lesson-view-button{
 display:inline-flex!important;align-items:center;justify-content:center;box-sizing:border-box;cursor:pointer;
 list-style:none;min-height:44px;width:fit-content;max-width:100%;padding:9px 14px!important;
 background:#f6ab26!important;color:#22190e!important;border:1px solid #d99018;border-radius:10px;
 line-height:1.3!important;font-size:15px!important;font-weight:650;text-align:center;white-space:normal!important;text-decoration:none!important}
.analytics .lesson-picker summary::-webkit-details-marker{display:none}
.analytics .lesson-picker summary:after{content:"";width:7px;height:7px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 2px 0 13px}
.analytics .lesson-picker[open] summary:after{transform:rotate(225deg);margin-top:4px}
.analytics .lesson-picker-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:8px;max-height:46vh;overflow:auto;padding:6px 4px;margin-top:8px}
.analytics .lesson-picker-list a{display:flex;align-items:center;gap:12px;color:inherit;text-decoration:none;padding:9px 12px;border:1px solid #b68b4d69;border-radius:9px;min-height:44px;min-width:0;overflow-wrap:anywhere}
.analytics .lesson-picker-list a b{font-variant-numeric:tabular-nums;min-width:2ch;text-align:center}
.analytics .lesson-picker-list a:hover{background:#f6ab2624}
.analytics .lesson-view-action{margin-top:7px}
.analytics .lesson-view-button:hover,.analytics .lesson-picker summary:hover{filter:brightness(1.07)}
.analytics .lesson-picker :focus-visible,.analytics .lesson-view-button:focus-visible{outline:2px solid currentColor;outline-offset:2px}
.analytics .completed-lesson-info>.lesson-view-button{opacity:1;margin-top:4px}
@media(max-width:767px){.analytics .lesson-picker summary.button,.analytics .lesson-view-action a.lesson-view-button{width:100%}}

.analytics-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px}
html[data-theme] body .analytics-actions a:is(.button,.student-work-button){display:inline-flex!important;align-items:center;justify-content:center;min-height:44px;font-size:15px;padding:8px 13px!important;white-space:normal;line-height:1.35;max-width:100%;margin:0}
@media(max-width:767px){html[data-theme] body.staff-portal main.analytics .staff-results td:first-child{width:100%!important;max-width:none!important;background:none!important;position:static!important}html[data-theme] body.staff-portal main.analytics .staff-results td[data-label]::before{white-space:normal!important;text-overflow:clip!important;width:auto!important;max-width:none!important;overflow:visible!important}.analytics-actions>a{width:100%;text-align:center}}
</style>"""


def waiting(start,account,course,revision,policy,finished=False):
    import module_completion
    message=('<main class="catalog"><section class="profile-card" data-lessons-closed>'
             '<h1>Доступ к урокам закрыт</h1><p>Когда преподаватель откроет урок, страница обновится автоматически. Ваша работа сохранена.</p>'
             '<a class="button" href="/modules">К модулям</a></section></main>')
    return p.response(start,p.page('Доступ к урокам',message+module_completion.watch(course,account,revision,stamp(policy),finished), placeholder=True))


def may_save(policy,course,done,count,data,saved):
    """Check under the same lock as the progress write. Never clear a locked answer."""
    if count>done and not available(policy,done,done):
        return False
    if not policy.get("restricted") and not policy["lessons"]:
        return True
    def denied(n):
        return not available(policy,n,done)
    old=saved or {}
    if course=='python':
        import admin_settings
        for n,spec in admin_settings.lesson_evidence().items():
            if n<0 or not denied(n):continue
            for field,keys in [('answers',[v['id'] for v in spec['quizzes']]),
                               ('drafts',spec['editors']),('solutions',spec['editors'])]:
                for k in keys:
                    if old.get(field,{}).get(k)!=data.get(field,{}).get(k):return False
        return True
    if course==academic.LINUX:
        # The interleaved readings use odd indexes, terminals use even ones.
        previous=old.get('terminal') or []
        updated=data.get('terminal') or []
        if not isinstance(updated,list):return False
        for i in range(max(len(previous),len(updated))):
            if denied(i*2) and (updated[i] if i<len(updated) else [])!=(previous[i] if i<len(previous) else []):
                return False
        try:
            edits=set(data.get('solved',[]))^set(old.get('solved',[]))
            return all(not denied(int(k.split(':')[0])) for k in edits)
        except (AttributeError,TypeError,ValueError):return False
    def changed(before,after,pattern,offset=0):
        for key in before.keys() | after.keys():
            m=re.match(pattern,key)
            if m and denied(int(m[1])-offset) and before.get(key)!=after.get(key):return True
        return False
    try:
        if changed(old.get('aiWorkStorage',{}),data.get('aiWorkStorage',{}),r'lesson-(\d+)\.'):return False
        a=old.get('native',{}).get('data',{})
        b=data.get('native',{}).get('data',{})
        if changed(a.get('notes',{}),b.get('notes',{}),r'^(\d+)$'):return False
        if changed(a.get('answers',{}),b.get('answers',{}),r'original-lesson-(\d+)-',1):return False
    except (AttributeError,TypeError,ValueError):
        return False
    return True


# The module frame owns the navigation bar. Restrictions win over progress,
# including in the read-only view after a student completes the module.
FRAME_RULES="""<script>
(()=>{
 const s=window.courseSeed,policy=s.manualAccess;
 const valid=n=>Number.isInteger(n)&&n>=0&&n<s.lessons;
 window.lessonAllowed=(n,done)=>valid(n)&&(s.adminOwn||s.review||
   (policy.lessons[n]??(n<=policy.through||(!policy.restricted&&n<=done))));
 window.manualLesson=n=>valid(n)&&(policy.lessons[n]??(n<=policy.through));
 window.pickLesson=(wanted,done)=>{
  const ok=n=>window.lessonAllowed(n,done);
  if(ok(wanted))return wanted;
  const last=Math.min(done,s.lessons-1);
  for(let i=last;i>=0;i--)if(ok(i))return i;
  for(let i=0;i<s.lessons;i++)if(ok(i))return i;
  return -1;
 };
})();
</script>"""


def prepare_extra(source, course):
    """Apply the same rules in each native course navigator without changing completion."""
    if course==academic.LINUX:
        source=source.replace('seed.adminOwn||seed.review||n<=completed','window.lessonAllowed(n,completed)')
        source=source.replace("show(index);\nif(completed%2&&completed<totalLessons&&!seed.review&&!seed.adminOwn)openExtra(index);",
            """if(seed.adminOwn||seed.review)show(index);
else{const first=window.pickLesson(Math.min(completed,totalLessons-1),completed);
 if(first%2)render();go(first)}""")
        source=source.replace("locked?'После урока '+(2*i+1):'3 мин'",
            "locked?(seed.manualAccess.lessons[2*i+1]===false?'Закрыт преподавателем':'После урока '+(2*i+1)):'3 мин'")
        source=source.replace('  show(i+1)\n });',
            """  render();go(window.pickLesson(2*i+2,completed))
 });""")
        source=source.replace("actions.append(action('← К уроку '+(2*i+1),()=>show(i)),next);",
            """const back=action('← К уроку '+(2*i+1),()=>go(2*i));
 actions.append(back,next);""")
        source=source.replace(" renderExtraLinks(i);",
            """ renderExtraLinks(i);
 const next=extraCards[i].querySelector('.op-forward'),back=next.previousElementSibling;
 back.disabled=!available(2*i);
 const follow=available(2*i+2),advance=canSave&&completed===2*i+1;
 next.disabled=!follow&&!advance&&window.pickLesson(completed,completed)===2*i+1;
 next.textContent=next.disabled?'Следующий урок закрыт':advance&&seed.manualAccess.lessons[2*i+2]===false?'Завершить урок':
  follow||advance?'Далее · '+title(i+1)+' →':'К доступному уроку';""")
        source=source.replace("const required=canSave&&2*index===completed;","const required=canSave&&2*index>=completed;")
        source=source.replace("cursor=records[index].length;promptView();",
            """if(!available(2*index+1)&&2*index!==completed&&!$('next').hidden){
   const only=window.pickLesson(completed,completed)===2*index;
   $('next').textContent=only?'Следующий урок закрыт':'К доступному уроку';
   if(only)$('next').disabled=true;
 }else if(2*index===completed&&seed.manualAccess.lessons[2*index+1]===false)$('next').textContent='Завершить урок';
 cursor=records[index].length;promptView();""")
        source=source.replace("if(index<extraLessons.length){render();openExtra(index)}",
            """render();go(window.pickLesson(2*index+1,completed))""")
        return source
    if 'window.aiLlmModule' in source:
        source=source.replace('adminOwn||requested<=data.unlocked','window.lessonAllowed(requested,data.unlocked)')
        source=source.replace("  $('who').textContent=[person.name","  current=window.pickLesson(current,data.unlocked);\n  $('who').textContent=[person.name")
        source=source.replace('function choose(index){\n  current=index;',
            'function choose(index){\n  index=window.pickLesson(index,data.unlocked);current=index;')
        source=source.replace('const locked=!adminOwn&&index>data.unlocked;','const locked=!window.lessonAllowed(index,data.unlocked);')
        source=source.replace("complete?'✓':locked?'○'","locked?'🔒':complete?'✓'")
        source=source.replace('if(current===lessons.length-1){if(!adminOwn)',
            '''if(!adminOwn&&!readonly&&current>data.unlocked){choose(window.manualLesson(current+1)?current+1:data.unlocked);return;}
    if(current===lessons.length-1){if(!adminOwn)''')
        source=source.replace("action(end,adminOwn?", "action(end,!adminOwn&&!readonly&&current>data.unlocked&&!window.manualLesson(current+1)?'К доступному уроку':adminOwn?")
        return source
    if 'function firstUnfinished()' in source:
        source=source.replace("const unlocked = window.courseSeed?.adminOwn ?", "const unlocked = (window.courseSeed?.adminOwn||window.courseSeed?.review) ?")
        source=source.replace('function firstUnfinished() {',"""if(window.courseSeed&&!courseSeed.review&&!courseSeed.adminOwn)
 completedIds=new Set(lessons.slice(0,courseSeed.work.completed).map(lesson=>lesson.id));
function firstUnfinished() {""")
        source=source.replace("const index = Math.min(requested >= 0 ? requested : (remembered >= 0 ? remembered : Math.min(completed,lessons.length-1)), unlocked);",
            "const index=window.pickLesson(requested>=0?requested:remembered,unlocked);")
        source=source.replace("i < completed ? ' ✓' : i > unlocked ? ' 🔒' : ''","i > unlocked ? ' 🔒' : i < completed ? ' ✓' : ''")
        source=source.replace('i > unlocked','!window.lessonAllowed(i,unlocked)')
        source=source.replace('seed?.adminOwn || n<=firstUnfinished()','window.lessonAllowed(n,firstUnfinished())')
        source=source.replace('completedIds.add(lesson.id);',
            '''if(index>firstUnfinished()){openLesson(window.pickLesson(index+1,firstUnfinished()));return;}
    completedIds.add(lesson.id);''')
        source=source.replace('footers[i].textContent = window.courseSeed?.adminOwn ?', """footers[i].textContent = i>completed&&window.manualLesson(i)&&!window.manualLesson(i+1)?'К доступному уроку':window.courseSeed?.adminOwn ?""")
    return source
