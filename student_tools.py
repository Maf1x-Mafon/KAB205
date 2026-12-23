import module_media
import html,json,re,time
import portal as p

def outline(course):
 import management as m,courses
 if course=='python':return m.lesson_names(),True
 import academic
 source=module_media.source_text(courses.source_path(course))
 import os_plan
 if course in os_plan.IDS or course==academic.LINUX:return courses.lesson_titles(source),True
 match=re.search(r'const\s+lessons\s*=\s*(\[.*?\]);',source,re.S)
 if match:
  try:
   rows=json.loads(match[1]);return [str(x[1]) if isinstance(x,list) and len(x)>1 else str(x) for x in rows],bool('window.aiLlmModule' in source)
  except (ValueError,TypeError):pass
 return ['Урок '+str(i+1) for i in range(courses.detected_lessons(source))],False

def reset(db,account,course,first,last):
 import admin_settings as st
 names,supported=outline(course)
 if not supported or not 0<=first<=last<len(names):raise ValueError()
 import exercise_time
 exercise_time.reset(db,account,course,first,last)
 if course=='python':
  import python_checks
  python_checks.reset(db,account,first,last)
  old=db.execute('SELECT payload FROM student_work WHERE account_id=?',(account,)).fetchone()
  progress=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
  work=json.loads(old[0]) if old else {'completed':progress[0] if progress else 0,'answers':{},'drafts':{},'solutions':{}}
  count=min(first,work.get('completed',0));rev=st.revision(db,account,course)+1
  for index,keys in st.lesson_keys().items():
   if not first<=index<=last:continue
   for key in keys['answers']:work.get('answers',{}).pop(key,None)
   for section in ('drafts','solutions'):
    for key in keys['editors']:work.get(section,{}).pop(key,None)
  work.update(completed=count,__revision=rev)
  db.execute('INSERT INTO student_work VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated',(account,json.dumps(work),int(time.time())))
  db.execute('INSERT INTO progress VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET completed=excluded.completed,updated=excluded.updated',(account,count,int(time.time())))
  db.execute('DELETE FROM learning_events WHERE account_id=? AND lesson>=?',(account,first+1))
 else:
  old=db.execute('SELECT payload,completed FROM extra_work WHERE course=? AND account=?',(course,account)).fetchone()
  work=json.loads(old[0]) if old else {'completed':0}
  count=min(first,old['completed'] if old else 0);rev=st.revision(db,account,course)+1
  import os_plan
  if course in os_plan.IDS:
   for key in ('starts','answers'):
    for ix in range(first,last+1):work.get(key,{}).pop(str(ix),None)
   if course==os_plan.EXAM:
    for key in ('locked','start','incidents','resumed'):work.pop(key,None)
  if 'terminal' in work:
   import academic
   if course==academic.LINUX:
    for pos in range(len(work['terminal'])):
     if first<=pos*2<=last:work['terminal'][pos]=[]
    work['solved']=[key for key in work.get('solved',[]) if not first<=int(key.split(':')[0])<=last]
   else:
    for pos in range(first,min(len(work['terminal']),last+1)):work['terminal'][pos]=[]
  native=work.setdefault('native',{});data=native.setdefault('data',{});data.update(unlocked=count,current=min(data.get('current',0),count),finished=False)
  for key in list(data.get('notes',{})):
   if str(key).isdecimal() and first<=int(key)<=last:data['notes'].pop(key,None)
  for key in list(data.get('answers',{})):
   match=re.search(r'lesson-(\d+)',key)
   if match and first<=int(match[1])-1<=last:data['answers'].pop(key,None)
  work.update(completed=count,__revision=rev,controls=[])
  db.execute('INSERT INTO extra_work VALUES(?,?,?,?,?) ON CONFLICT(course,account) DO UPDATE SET payload=excluded.payload,completed=excluded.completed,updated=excluded.updated',(course,account,json.dumps(work),count,int(time.time())))
  db.execute('DELETE FROM extra_events WHERE course=? AND account=? AND lesson>=?',(course,account,first+1))
 db.execute('INSERT INTO work_revision VALUES(?,?,?) ON CONFLICT(account,course) DO UPDATE SET revision=excluded.revision',(account,course,rev))

def controls(course_rows,python=True):
 info={'python':{'names':outline('python')[0],'range':True}}
 if not python:info.clear()
 for c in course_rows:
  names,supported=outline(c['id']);info[c['id']]={'names':names,'range':supported}
 options=('<option value="python">Базовый Python</option>' if python else '')+''.join('<option value="'+c['id']+'">'+html.escape(c['title'])+'</option>' for c in course_rows)
 blob=json.dumps(info,ensure_ascii=False).replace('<','\u003c')
 return f'''<section class="profile-card student-reset-panel"><h2>Сброс прогресса</h2><p>Выберите модуль и область сброса. Для диапазона прогресс вернётся к первому выбранному уроку. Ответы вне диапазона сохранятся.</p><form method="post" id="reset-selection" onsubmit="return confirm(&quot;Сбросить выбранные данные? Отменить это действие нельзя.&quot;)"><input type="hidden" name="action" value="reset_selection"><label>Модуль<select name="course">{options}</select></label><label>Что сбросить<select name="reset_mode"><option value="all">Весь модуль: прогресс и ответы</option><option value="range">Выбранные уроки</option></select></label><div class="reset-range" hidden><label>С урока<select name="first"></select></label><label>По урок включительно<select name="last"></select></label></div><label>Причина уведомления<select name="reason_preset"><option value="">Без причины / свой текст</option><option value="Подозрительная активность (возможное использование искусственного интеллекта или сторонних помощников). Требуется повторное самостоятельное выполнение.">Подозрение на несамостоятельное выполнение</option><option value="Повторное прохождение по согласованию с преподавателем.">Повторное прохождение</option><option value="Исправление технической ошибки в сохранённой работе.">Техническая причина</option></select></label><label>Причина для студента<textarea name="reason" rows="3" maxlength="1000" placeholder="Необязательно"></textarea></label><button class="secondary">Сбросить выбранное и уведомить</button></form></section><script>
(()=>{{const info={blob},form=document.getElementById('reset-selection'),course=form.elements.course,mode=form.elements.reset_mode,first=form.elements.first,last=form.elements.last,range=form.querySelector('.reset-range');
function fill(){{const meta=info[course.value];first.replaceChildren();last.replaceChildren();meta.names.forEach((name,i)=>{{for(const select of [first,last]){{const option=document.createElement('option');option.value=i;option.textContent=(i+1)+'. '+name;select.append(option);}}}});last.value=String(meta.names.length-1);mode.querySelector('[value=range]').disabled=!meta.range;if(!meta.range)mode.value='all';range.hidden=mode.value!=='range';first.dispatchEvent(new Event('change'));last.dispatchEvent(new Event('change'));}}
form.elements.reason_preset.addEventListener('change',()=>{{form.elements.reason.value=form.elements.reason_preset.value}});course.addEventListener('change',fill);mode.addEventListener('change',()=>range.hidden=mode.value!=='range');first.addEventListener('change',()=>{{if(Number(last.value)<Number(first.value)){{last.value=first.value;last.dispatchEvent(new Event('change'));}}}});fill();}})();
</script>'''

def description(title,source=''):
 low=title.casefold()
 if 'python' in low or 'питон' in low:return 'Основы Python: переменные, типы данных, условия, циклы, функции и практические задания.'
 if 'llm' in low or 'искусствен' in low or ' ии' in ' '+low or 'промпт' in low or 'промт' in low:return 'Основы искусственного интеллекта и больших языковых моделей: составление промптов, проверка ответов и практическое применение ИИ.'
 match=re.search(r'<meta\b[^>]*name=["\x27]description["\x27][^>]*content=["\x27]([^"\x27]+)',source,re.I)
 if match:return html.unescape(match[1]).strip()[:280]
 return 'Учебный модуль «'+title.strip()[:120]+'»: основные понятия, примеры и практические задания для закрепления материала.'
