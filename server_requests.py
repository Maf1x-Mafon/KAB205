"""Bounded conversational requests; data changes always require a separate confirmation."""
import json,re,time,unicodedata
from difflib import SequenceMatcher

def normalize(text):
 return re.sub(r'[^\w]+',' ',unicodedata.normalize('NFKC',text).casefold().replace('ё','е')).strip()

def detect(text):
 value=normalize(text)
 if re.search(r'разблок|откро\w*\s+доступ|восстанов\w*\s+доступ',value):return 'unblock_student'
 if re.search(r'заблок|закро\w*\s+доступ|блокир',value):return 'block_student'
 if re.search(r'откат|верн\w*.*урок|верну\w*.*урок',value):return 'rollback_progress'
 if re.search(r'удал\w*\s+(?:пользовател|ученик|студент|аккаунт)',value):return 'delete_student'
 if re.search(r'(?:сброс|очист|обнул|отмен)\w*.*(?:прогресс|результат|ответ)',value):return 'rollback_progress' if re.search(r'урок|заняти',value) else 'reset_progress'
 if re.search(r'ресурс|производительност|нагрузк|состояни|статус|status|cpu|ram|процессор|памят|диск|аптайм|uptime',value):return 'resources'
 if re.search(r'материал|файл|проводник',value):return 'files'
 return 'unknown'

def targets(text,students):
 query=normalize(text);query_words=set(query.split());ranked=[]
 supplied=re.findall(r'ии\s*\d+|(?<!\w)\d{2}\s*ис\s*\d+\s+\d+\b',query)
 for student in students:
  words=normalize(student['name']).split();group=normalize(student['group_code']).replace(' ','')
  if supplied and not any(g.replace(' ','')==group for g in supplied):continue
  if words and all(w in query_words for w in words):score=1.0
  elif words and len(words[0])>=4 and words[0] in query_words:score=.8
  else:
   matches=[max((SequenceMatcher(None,w,q).ratio() for q in query_words if len(q)>=4),default=0) for w in words]
   score=sum(matches)/len(matches) if matches and min(matches)>=.78 else 0
  if score>=.8:ranked.append((score,student))
 if not ranked:return []
 best=max(score for score,_ in ranked)
 return [s for score,s in ranked if score>=best-.03][:12]

ORDINALS={'перв':1,'втор':2,'трет':3,'четверт':4,'пят':5,'шест':6,'седьм':7,'восьм':8,'девят':9,'десят':10,'одиннадцат':11,'двенадцат':12,'тринадцат':13,'четырнадцат':14,'пятнадцат':15,'шестнадцат':16,'семнадцат':17,'восемнадцат':18,'девятнадцат':19,'двадцат':20}

def numbered(query,noun):
 hit=re.search(noun+r'\w*\s*(\d+)',query) or re.search(r'(\d+)\s*'+noun+r'\w*',query)
 if hit:return int(hit[1])
 for word,number in ORDINALS.items():
  if re.search(word+r'\w*\s+'+noun+r'\w*',query):return number
 return None

def module_target(text,modules,allow_bare=False):
 query=normalize(text);number=numbered(query,'модул')
 if allow_bare and query.isdecimal():number=int(query)
 if number is not None:return next((m for m in modules if m['number']==number),None)
 selected=[]
 for m in modules:
  title=normalize(m['title'])
  if title in query or m['id']=='python' and re.search(r'python|питон',query):selected.append(m)
 if len(selected)==1:return selected[0]
 words=set(query.split());ranked=[]
 for m in modules:
  required={w for w in normalize(m['title']).split() if len(w)>2 and w not in ('для','при','работе')}
  score=len(required&words)/max(1,len(required))
  if score>=.6:ranked.append((score,m))
 ranked.sort(key=lambda x:x[0],reverse=True)
 if ranked and (len(ranked)==1 or ranked[0][0]>ranked[1][0]):return ranked[0][1]
 return None

def resolve(task,text,students,modules):
 action=task['action'];task['query']=(task.get('query','')+' '+text).strip()[-4000:];query=task['query']
 if task.get('student') is None:
  pool=students
  if task.get('candidates'):
   pool=[s for s in students if s['id'] in task['candidates']]
   answer=normalize(text)
   if answer.isdecimal() and len(answer)==3:
    pool=[s for s in pool if normalize(s['group_code']).endswith(answer)]
   elif answer.isdecimal() and 1<=int(answer)<=len(pool):pool=[pool[int(answer)-1]]
  candidates=targets(query,pool)
  if task.get('candidates') and len(pool)==1:candidates=pool
  if action in ('reset_progress','rollback_progress'):candidates=[s for s in candidates if s['account_id']]
  if len(candidates)!=1:
   task['candidates']=[s['id'] for s in candidates]
   if candidates:
    options='; '.join(str(i+1)+'. '+s['name']+' · '+s['group_code'] for i,s in enumerate(candidates))
    return 'Есть несколько совпадений: '+options+'. Уточните группу, полное имя или номер варианта.',None,task
   return 'Какого студента выбрать? Напишите имя и фамилию. Группа нужна только при совпадениях.',None,task
  task['student']=candidates[0]['id'];task.pop('candidates',None)
 student=next((s for s in students if s['id']==task['student']),None)
 if not student:return 'Студент больше не найден. Повторите запрос.',None,None
 name=student['name']+' ('+student['group_code']+')'
 if action in ('reset_progress','rollback_progress') and not task.get('course'):
  if action=='reset_progress' and re.search(r'все\w*\s+модул|весь\s+прогресс|полностью',normalize(query)):task['course']='all'
  else:
   selected=module_target(query,modules) or module_target(text,modules,allow_bare=task.get('step')=='module')
   if selected:task['course']=selected['id']
   else:
    task['step']='module'
    return 'Для '+name+' какой модуль выбрать? '+ '; '.join(str(m['number'])+'. '+m['title'] for m in modules)+'.',None,task
 if action=='rollback_progress' and task.get('lesson') is None:
  lesson=numbered(normalize(query),'урок') or numbered(normalize(query),'заняти')
  if task.get('step')=='lesson' and normalize(text).isdecimal():lesson=int(normalize(text))
  module=next(m for m in modules if m['id']==task['course'])
  if lesson is None:
   task['step']='lesson'
   return 'К началу какого урока вернуть '+name+'? В модуле «'+module['title']+'» '+str(module['lessons'])+' уроков. Напишите номер.',None,task
  if not 1<=lesson<=module['lessons']:
   task['step']='lesson';task['query']=''
   return 'Номер урока должен быть от 1 до '+str(module['lessons'])+'. Уточните номер.',None,task
  task['lesson']=lesson
 item={'action':action,'roster':student['id'],'course':task.get('course','all')}
 if task.get('lesson') is not None:item['lesson']=task['lesson']
 labels={'reset_progress':'Сброс прогресса','rollback_progress':'Возврат к выбранному уроку','delete_student':'Удаление ученика','block_student':'Блокировка доступа','unblock_student':'Восстановление доступа'}
 return labels[action]+': '+name+'. Проверьте параметры в карточке команды и подтвердите выполнение.',item,None

def respond(text,login,db=None):
 import portal as p,community as c,management
 if db is None:
  with p.database() as connection:return respond(text,login,db=connection)
 row=db.execute('SELECT state,updated FROM server_dialogues WHERE login=?',(login,)).fetchone()
 pending=json.loads(row['state']) if row and row['updated']>time.time()-900 else []
 if re.fullmatch(r'(?:отмена|отмени|стоп|забудь|cancel)',normalize(text)):
  db.execute('DELETE FROM server_dialogues WHERE login=?',(login,));return 'Незавершённые запросы отменены.',[]
 students=[dict(r) for r in db.execute('SELECT r.id,r.name,r.group_code,a.id account_id FROM roster r LEFT JOIN accounts a ON a.roster_id=r.id')]
 modules=[{'id':'python','title':db.execute('SELECT title FROM module_meta WHERE id=1').fetchone()[0],'lessons':management.total(),'number':1}]
 modules += [{**dict(r),'number':i+2} for i,r in enumerate(db.execute('SELECT id,title,lessons FROM extra_courses ORDER BY rowid'))]
 fragments=[x.strip() for x in re.split(r'[;\n]+|\s+(?:а также|затем|потом)\s+|\s+и\s+(?=(?:сброс|очист|обнул|удал|покаж|откро|ресурс|производительн|заблок|разблок|откат))',text,flags=re.I) if x.strip()][:8]
 answers=[];actions=[]
 for fragment in fragments:
  intent=detect(fragment)
  if intent=='resources':answers.append(c.resources());continue
  if intent=='files':answers.append('Открыть учебные материалы можно кнопкой ниже.');actions.append({'action':'files'});continue
  if intent=='unknown' and pending:
   task=pending.pop(0)
  elif intent in ('reset_progress','rollback_progress','delete_student','block_student','unblock_student'):
   task={'action':intent,'query':''}
  else:
   answers.append('Можно запросить ресурсы, откатить прогресс к уроку, сбросить прогресс, заблокировать или разблокировать студента. Для отмены уточнений напишите «отмена».');continue
  answer,item,task=resolve(task,fragment,students,modules);answers.append(answer)
  if item:actions.append(item)
  if task:pending.insert(0,task)
 db.execute('INSERT INTO server_dialogues VALUES(?,?,?) ON CONFLICT(login) DO UPDATE SET state=excluded.state,updated=excluded.updated',(login,json.dumps(pending[:8],ensure_ascii=False),int(time.time())))
 return '\n\n'.join(answers) or 'Введите запрос.',actions
