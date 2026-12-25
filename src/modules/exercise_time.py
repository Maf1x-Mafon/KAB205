"""Server-owned exercise timestamps, independent of saved work and progress."""
import json
import re
import time
from urllib.parse import parse_qs

import portal as p
import module_policy


def setup():
 with p.database() as db:
  db.execute('''CREATE TABLE IF NOT EXISTS exercise_times(
   account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
   course TEXT NOT NULL,exercise TEXT NOT NULL,
   started INTEGER NOT NULL,last_edit INTEGER NOT NULL,
   PRIMARY KEY(account,course,exercise))''')


def read(db,account,course,*,include_starts=False):
 """Return timer metadata for a render or completion snapshot; never write."""
 return {row['exercise']:{'started':row['started'],'last_edit':row['last_edit']}
         for row in db.execute('SELECT exercise,started,last_edit FROM exercise_times WHERE account=? AND course=? ORDER BY exercise',(account,course)) if include_starts or not row['exercise'].endswith('-practice')}


def reset(db,account,course,first=None,last=None):
 """Use the caller's reset transaction; lesson prefixes are zero based."""
 if first is None:
  db.execute('DELETE FROM exercise_times WHERE account=? AND course=?',(account,course))
 else:
  keys=[]
  for key in read(db,account,course,include_starts=True):
   match=re.fullmatch(r'(\d+)-[A-Za-z0-9_.:-]+',key)
   if match and int(match[1])>=first and (last is None or int(match[1])<=last):keys.append((account,course,key))
  db.executemany('DELETE FROM exercise_times WHERE account=? AND course=? AND exercise=?',keys)


def response(start,data,status='200 OK',headers=None):
 return p.response(start,json.dumps(data,ensure_ascii=False),status,content_type='application/json',headers=headers or [])


def access(db,account,course,administrator):
 """Check visibility and prerequisites using the caller's transaction."""
 if course=='python':
  row=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()
 else:
  row=db.execute('SELECT rowid AS ordinal,visible FROM extra_courses WHERE id=?',(course,)).fetchone()
 if not row or (not administrator and not row['visible']):return '404 Not Found'
 if administrator:return None
 import courses
 if courses.prerequisite_in(db,account,course):return '403 Forbidden'
 return None


def completed(db,account,course):
 """Completion is server-owned; completed personal results cannot be edited."""
 if account is None:return False
 if course=='python':
  import management as m
  row=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
  return bool(row and row[0]>=m.total())
 row=db.execute('SELECT w.completed,c.lessons FROM extra_courses c LEFT JOIN extra_work w ON w.course=c.id AND w.account=? WHERE c.id=?',(account,course)).fetchone()
 return bool(row and row[0] is not None and row[0]>=row[1])


def snapshot(db,account,course):
 import admin_settings
 accepted={}
 if course=='python' and account is not None:
  accepted=dict(db.execute('SELECT exercise,coalesce(passed_at,updated*1000) FROM exercise_checks WHERE owner=? AND passed=1',('student:'+str(account),)))
 return {'accepted':accepted,'course':course,'account_id':account,
         'revision':admin_settings.revision(db,account,course) if account is not None else 0,
         'timers':read(db,account,course) if account is not None else {},
         'now':time.time_ns()//1_000_000}



def route(env,start,active):
 if env.get('PATH_INFO')!='/exercise-time':return None
 import management as m,admin_settings,admin_domain
 method=env.get('REQUEST_METHOD')
 if active and method=='POST':return response(start,{'error':'Only students can record exercise times.'},'403 Forbidden')
 who=None if active else m.student(env)
 if not active and not who:return response(start,{'error':'Authentication required.'},'401 Unauthorized')
 if method not in ('GET','POST'):return response(start,{'error':'Method not allowed.'},'405 Method Not Allowed')
 params=parse_qs(env.get('QUERY_STRING',''),keep_blank_values=True)
 account=who[0] if who else None
 if 'student' in params:
  target=params['student'][0]
  if not active:return response(start,{'error':'Student override requires an administrator.'},'403 Forbidden')
  if not re.fullmatch(r'[0-9]{1,18}',target) or int(target)<=0:return response(start,{'error':'Invalid student.'},'400 Bad Request')
  account=int(target)
 course=params.get('course',['python'])[0]
 data=None
 if method=='POST':
  if env.get('HTTP_ORIGIN') not in (p.ORIGIN,admin_domain.ADMIN):return response(start,{'error':'Invalid origin.'},'403 Forbidden')
  try:
   length=int(env.get('CONTENT_LENGTH','0'))
   if not 0<length<=8192:raise ValueError()
   data=json.loads(env['wsgi.input'].read(length))
   if not isinstance(data,dict):raise ValueError()
   course=data.get('course',course)
   if 'course' in params and course!=params['course'][0]:raise ValueError()
   key=data.get('exercise')
   if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}',key):raise ValueError()
   if type(data.get('account_id')) is not int or data['account_id']!=account:
    return response(start,{'error':'Account changed. Reload the page.'},'403 Forbidden')
   if type(data.get('revision')) is not int or data['revision']<0:raise ValueError()
  except (ValueError,TypeError,UnicodeError):return response(start,{'error':'Invalid timer request.'},'400 Bad Request')
 if not isinstance(course,str) or not 0<len(course)<=200:return response(start,{'error':'Invalid course.'},'400 Bad Request')
 with p.database() as db:
  # Serialize with admin resets; check revision only after acquiring the lock.
  if method=='POST':db.execute('BEGIN IMMEDIATE')
  else:db.execute('BEGIN')
  if account is not None and not db.execute('SELECT 1 FROM accounts WHERE id=?',(account,)).fetchone():
   return response(start,{'error':'Student not found.'},'404 Not Found')
  denied=access(db,account,course,bool(active))
  if denied:return response(start,{'error':'Course unavailable.'},denied)
  if method=='POST':
   if data['revision']!=admin_settings.revision(db,account,course):
    return response(start,dict(snapshot(db,account,course),error='Progress was reset. Reload the module.'),'409 Conflict')
   if completed(db,account,course):return response(start,{'error':'Completed results are read-only.'},'403 Forbidden')
   marker=re.fullmatch(r'(0|[1-9][0-9]{0,3})-practice',key)
   if marker:return start_practice(db,account,course,int(marker[1]),start)
   now=time.time_ns()//1_000_000
   db.execute('''INSERT INTO exercise_times(account,course,exercise,started,last_edit) VALUES(?,?,?,?,?)
    ON CONFLICT(account,course,exercise) DO UPDATE SET last_edit=max(exercise_times.last_edit,excluded.last_edit)''',(account,course,key,now,now))
  result=snapshot(db,account,course)
 return response(start,result)


def _map(value):
 return value if isinstance(value,dict) else {}

def _fields(course,work):
 """Comparable student inputs. Exclude navigation, validation and timer metadata."""
 work=_map(work)
 if course=='python':
  import admin_settings
  answers=_map(work.get('answers'))
  drafts=_map(work.get('drafts'))
  solutions=_map(work.get('solutions'))
  for idx,spec in admin_settings.lesson_evidence().items():
   if idx<0:continue
   for key in spec['editors']:
    value=(solutions.get(key) or '',drafts.get(key) or '')
    if any(value):yield key,value
   for quiz in spec['quizzes']:
    val=answers.get(quiz['id'])
    if isinstance(val,list) and any(val):yield f"{idx}-q{quiz['id']}",val
  return
 import academic
 if course==academic.LINUX:
  commands=work.get('terminal')
  if isinstance(commands,list):
   for i,log in enumerate(commands[:6]):
    if log:yield f'{2*i}-terminal',log
  for key in work.get('solved') or []:
   if isinstance(key,str) and re.fullmatch(r'(?:[0-9]|10):(?:[0-9]+|result)',key):
    yield key.replace(':','-q'),True
  return
 native=_map(_map(work.get('native')).get('data'))
 for k,v in _map(native.get('notes')).items():
  if re.fullmatch('[0-9]{1,4}',k) and v:yield k+'-notes',v
 for k,v in _map(native.get('answers')).items():
  m=re.fullmatch(r'original-lesson-([1-9][0-9]{0,2})-([a-zA-Z0-9_.-]{1,100})',k)
  if m and v:yield str(int(m[1])-1)+'-native-'+m[2],v
 for k,v in _map(work.get('aiWorkStorage')).items():
  m=re.fullmatch(r'lesson-([0-9]{1,3})\.([a-zA-Z0-9_.-]{1,100})',k)
  if m and v not in ('',None) and not k.endswith(('.passed','.done')):
   yield m[1]+'-work-'+m[2],v

def record_changes(db,account,course,before,after):
 """Run inside the validated work save, before serializing completion history."""
 prior=dict(_fields(course,before))
 current=dict(_fields(course,after))
 changes=[k for k in current.keys()|prior.keys() if current.get(k)!=prior.get(k)]
 if changes:
  now=time.time_ns()//1_000_000
  db.executemany('''INSERT INTO exercise_times(account,course,exercise,started,last_edit)
     VALUES(?,?,?,?,?) ON CONFLICT(account,course,exercise) DO UPDATE SET
     last_edit=max(exercise_times.last_edit,excluded.last_edit)''',
     ((account,course,k,now,now)for k in changes))
 return read(db,account,course)

def bind_review(source,course):
 """Keep stable task IDs when a terminal or a pandas editor is reused."""
 import academic
 if course==academic.LINUX:
  for expr in ["(2*i+1)+':'+n","(2*i)+':0'"]:
   decl='const key='+expr+';'
   source=source.replace(decl,decl+"box.dataset.reviewTime=key.replace(':','-q');",1)
  source=source.replace("src.value=baseline[index].join(", """trial.dataset.reviewTime=String(2*index)+'-terminal';
 const result=document.getElementById('result-check');
 if(result)result.dataset.reviewTime=String(2*index)+'-qresult';
 src.value=baseline[index].join(""",1)
 elif 'pandas-lab' in source:
  source=source.replace('const draft=drafts.get(p.index)??storage.read(key());',"""p.box.dataset.reviewTime=key().replace(/^lesson-([0-9]+)[.]/,'$1-work-');
     const draft=drafts.get(p.index)??storage.read(key());""",1)
 if 'aiLlmModule' in source:
  source=source.replace("notes.value=data.notes[current]","practice.dataset.reviewTime=String(current)+'-notes';notes.value=data.notes[current]",1)
 return source


# One server-owned start per lesson and attempt. Never use client elapsed time.
PRACTICE_MS=150_000

from functools import lru_cache

@lru_cache(maxsize=32)
def _lab_plan(path,mtime,size):
 from pathlib import Path
 s=Path(path).read_text()
 rows=studio_rows(s)
 if rows:return {i:('project',0) for i,row in enumerate(rows) if row.get('type')=='practice'}
 result={}
 if 'pandas-lab' in s:
  tasks=json.JSONDecoder().raw_decode(s.split('const tasks=',1)[1])[0] if 'const tasks=' in s else {}
  pattern=r'<pre\b[^>]*\bdata-eda-editor\b' if 'pre[data-eda-editor]' in s else r'<pre\b'
  for a in re.finditer(r'<article\b[^>]*\bid="lesson-(\d+)"[^>]*>(.*?)</article>',s,re.S):
   if re.search(pattern,a[2]):
    result[int(a[1])]=('lab',len(tasks.get(a[1],[])))
 if '.draft' in s:
  for block in re.findall(r'for \(const id of \[([^\]]*)\]\)',s):
   for i in re.findall(r"'lesson-(\d+)'",block):result[int(i)]=('project',0)
 return result

def practice(course,index):
 import academic
 if course=='python':
  import admin_settings
  keys=admin_settings.lesson_evidence().get(index,{}).get('editors')
  return ('python',keys) if keys else None
 if course==academic.LINUX:
  import linux_checks
  return ('terminal',0) if index%2==0 and 0<=index<linux_checks.TOTAL else None
 import courses
 path=courses.source_path(course)
 stat=path.stat()
 return _lab_plan(str(path),stat.st_mtime_ns,stat.st_size).get(index)

# Common lesson types for outlines, lessons and read-only reviews.
FORMAT_LABELS = {'book':'Методический урок', 'practice':'Практический урок',
                 'test':'Тестирование', 'exam':'Экзамен · практика'}

def lesson_formats(course,total):
 import os_plan
 if course in os_plan.PLANS:
  return ['exam' if course==os_plan.EXAM else 'practice' if row.get('task') else 'book'
          for row in os_plan.PLANS[course]]
 # The opening page of each standalone test is an instruction sheet.
 if course in ('a689d32dd5571574','de2e8fc5d1ac63c6'):
  return ['test' if i else 'book' for i in range(total)]
 try:
  if course!='python':
   import courses
   rows=studio_file(courses.source_path(course))
   if rows:return [lesson.get('type','book') for lesson in rows]
  return ['practice' if practice(course,i) else 'book' for i in range(total)]
 except (OSError,UnicodeError,ValueError):
  # An unavailable source must not make the progress page unavailable.
  return [None]*total

def navigation_formats(course,total):
 data={'types':lesson_formats(course,total),'labels':FORMAT_LABELS}
 return '<script type="application/json" id="lesson-formats">'+json.dumps(data)+'</script>'


def start_practice(db,account,course,index,start):
 import lesson_grants
 row=(db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)) if course=='python'
      else db.execute('SELECT completed FROM extra_work WHERE account=? AND course=?',(account,course))).fetchone()
 done=row[0] if row else 0
 if index<done:return response(start,{'previous':True})
 if not lesson_grants.available(lesson_grants.state(db,account,course),index,done):
  if index>done:return response(start,{'pending':True})
  return response(start,{'error':'Lesson locked'},'403 Forbidden')
 plan=practice(course,index)
 if not plan:return response(start,{'previous':True})
 key=f'{index}-practice'
 now=time.time_ns()//1_000_000
 db.execute('INSERT OR IGNORE INTO exercise_times(account,course,exercise,started,last_edit) VALUES(?,?,?,?,?)',(account,course,key,now,now))
 stamp=db.execute('SELECT started FROM exercise_times WHERE account=? AND course=? AND exercise=?',(account,course,key)).fetchone()[0]
 return response(start,{'first':bounds(course,index)[0],'remaining':max(0,stamp+PRACTICE_MS-now) if module_policy.enabled(db,course) else 0,'kind':plan[0],'tasks':plan[1] if plan[0]=='lab' else 0})

def _code(text):
 return isinstance(text,str) and any(line.strip() and not line.lstrip().startswith('#') for line in text.splitlines())

def practice_error(db,account,course,index,work,check_time=True):
 plan=practice(course,index)
 if not plan:return None
 row=db.execute('SELECT started FROM exercise_times WHERE account=? AND course=? AND exercise=?',(account,course,f'{index}-practice')).fetchone()
 if check_time and module_policy.enabled(db,course) and (not row or time.time_ns()//1_000_000-row[0]<PRACTICE_MS):
  return 'На практический урок отводится минимум 150 секунд. Дождитесь окончания таймера.'
 kind,tasks=plan
 if kind=='python':
  if not all(_code(_map(work.get('solutions')).get(k)) for k in tasks):return 'Заполните все решения.'
 elif kind=='terminal':
  records=work.get('terminal')
  if not isinstance(records,list) or len(records)<=index//2 or not isinstance(records[index//2],list) or not any(map(_code,records[index//2])):
   return 'Выполните команды в терминале.'
 else:
  values=_map(work.get('aiWorkStorage'))
  base=f'lesson-{index}.'
  if kind=='project':
   if not any(isinstance(values.get(base+k),str) and values[base+k].strip() for k in ('draft','project-link')):
    return 'Заполните черновик или прикрепите работу.'
  else:
   prefix=base+'pandas-lab.'
   labs={k[len(prefix):]:v for k,v in values.items() if k.startswith(prefix) and re.fullmatch(r'(?:\d+|example-\d+)',k[len(prefix):])}
   if not labs or not all(_code(v) for v in labs.values()) or not all(_code(labs.get(str(i))) for i in range(1,tasks+1)):
    return 'Заполните редактор и все задания урока.'
 return None


# Keys are inclusive zero-based ends of the sections in the course outlines.
BLOCKS={"python":{"7":["Стартовый код",["print()","Вывод на экран"],["input()","Чтение строки"],["x = 5","Записать 5 в x"],["2 ** 3","8"],["7 // 2","3"],["7 % 2","1"],["# заметка","Комментарий"],["3 * 4","12"]],"20":["Лаборатория типов",["int","Целое число"],["float","Число с точкой"],["str","Строка"],["bool","Логическое значение"],["list","Изменяемая последовательность"],["tuple","Кортеж"],["dict","Пары ключ и значение"],["set","Уникальные элементы"]],"31":["Развилка",["if","Начало условия"],["elif","Ещё одна проверка"],["else","Оставшийся случай"],["and","Нужны оба условия"],["or","Достаточно одного"],["not","Отрицание"],["!=","Не равно"],["in","Проверка вхождения"]],"48":["Петля времени",["for","Перебор элементов"],["while","Пока условие истинно"],["break","Выход из цикла"],["continue","К следующей итерации"],["range(3)","0, 1, 2"],["range(1, 4)","1, 2, 3"],["range(4, 0, -2)","4, 2"],["enumerate","Номер и элемент"]],"58":["Мастерская функций",["len","Длина"],["max","Наибольшее"],["min","Наименьшее"],["sum","Сумма"],["sorted","Новый сортированный список"],["abs","Модуль числа"],["import","Подключить модуль"],["round","Округление"]],"71":["Фабрика кода",["def","Объявление функции"],["return","Вернуть результат"],["None","Результат без return"],["*args","Позиционные аргументы в кортеже"],["**kwargs","Именованные аргументы в словаре"],["lambda","Безымянная функция"],["f()","Вызвать f без аргументов"],["Рекурсия","Вызов себя"]]},"b2604ac001000001":{"3":["Путь к файлу",["pwd","Текущий каталог"],["ls","Список файлов"],["cd ..","На уровень выше"],["mkdir","Создать каталог"],["cat","Вывести содержимое файла"],["whoami","Имя пользователя"],["/","Корень системы файлов"],["~","Домашний каталог"]],"7":["Ключи от системы",["id","UID и группы"],["sudo","Запуск с другими правами"],["chmod","Изменить права"],["chown","Сменить владельца"],["useradd","Создать пользователя"],["apt update","Обновить список пакетов"],["apt install","Установить пакет из репозитория"],["dpkg -i","Установить локальный deb"]],"10":["Дежурный инженер",["ip addr","Адреса интерфейсов"],["ip route","Таблица маршрутов"],["ping","Проверить отклик ICMP"],["ssh","Удалённый терминал"],["systemctl status","Состояние службы"],["systemctl start","Запустить сейчас"],["systemctl enable","Включить автозапуск"],["journalctl","Системный журнал"]]},"40736f1e08b8f81c":{"3":["Фабрика смыслов",["Токен","Единица текста модели"],["Контекст","Информация в текущем запросе и истории"],["LLM","Большая языковая модель"],["Датасет","Набор данных"],["Обучение","Настройка параметров модели"],["Генерация","Создание нового ответа"],["Классификация","Выбор категории"],["Параметры","Числа, хранящие выученные связи"]],"9":["Собери промпт",["Роль","Ты редактор"],["Задача","Сократи письмо"],["Формат","Верни таблицу"],["Ограничение","До 50 слов"],["Аудитория","Для первокурсников"],["Пример","Образец готового ответа"],["Критерий","Сохрани все даты"],["Декомпозиция","Разбей задачу на шаги"]],"12":["Следопыт источников",["Веб-поиск","Найти свежие публикации"],["RAG","Поиск контекста перед генерацией"],["Цитата","Дословный фрагмент"],["Первоисточник","Исходный документ"],["Галлюцинация","Правдоподобный вымысел"],["Фактчекинг","Сверка утверждений"],["Эмбеддинг","Числовой вектор смысла"],["База знаний","Собрание документов"]]},"ad5346b1e4d61b9c":{"5":["Карта задач",["ICE","Влияние, уверенность, простота"],["WSJF","Цена задержки к размеру работы"],["Частота","Как часто повторяется"],["Рутина","Однотипные действия"],["Вход","Что получили"],["Выход","Что создали"],["Риск","Что может пойти не так"],["Трудозатраты","Сколько времени уходит"]],"10":["Аудит отдела",["Интервью","Разговор с исполнителем"],["Хронометраж","Замер времени"],["Узкое место","Этап, сдерживающий поток"],["Дублирование","Повтор одного действия"],["AS IS","Как процесс устроен сейчас"],["TO BE","Желаемая схема"],["Владелец","Отвечает за процесс"],["Базовая линия","Показатели до изменений"]],"13":["Чемодан инструментов",["OCR","Текст со скана"],["Распознавание речи","Запись в текст"],["Синтез речи","Текст в аудио"],["Перевод","Текст на другом языке"],["Резюме","Сжать длинный отчёт"],["Извлечение","Выбрать даты из письма"],["Чат-бот","Диалог с клиентом"],["Кластеризация","Найти похожие группы"]],"18":["Старт пилота",["Гипотеза","Проверяемое предположение"],["Пилот","Пробный запуск"],["Метрика","Число для оценки"],["Порог успеха","Какой результат устроит"],["Выборка","Примеры для проверки"],["Бюджет","Лимит расходов"],["Откат","Возврат к прежней схеме"],["Масштабирование","Расширение внедрения"]],"20":["Защита плана",["Цель","Зачем внедряем"],["Срок","К какой дате"],["Ответственный","Кто ведёт этап"],["Ресурсы","Что понадобится"],["Зависимость","Что нужно сделать раньше"],["Приёмка","Как подтвердим готовность"],["Мониторинг","Контроль после запуска"],["Обучение команды","Подготовка пользователей"]]},"c07f1c83cd8c4393":{"5":["Поиск по смыслу",["Вектор","Набор чисел"],["Эмбеддинг","Векторное представление объекта"],["Индекс","Структура для быстрого поиска"],["Чанк","Часть документа"],["Top-k","Число лучших совпадений"],["Косинусная близость","Сходство направлений"],["Метаданные","Сведения об источнике"],["Реранкинг","Повторное упорядочивание"]],"8":["Тренер модели",["Дообучение","Адаптация весов к задаче"],["Эпоха","Проход по обучающей выборке"],["Батч","Порция примеров"],["Валидация","Контроль во время разработки"],["Тест","Итоговая независимая оценка"],["Переобучение","Запомнила примеры, плохо обобщает"],["Разметка","Эталонные ответы"],["LoRA","Обучение небольших адаптеров"]],"14":["Цепь автоматизации",["Триггер","Запускает сценарий"],["Узел","Один шаг в n8n"],["Webhook","Принимает внешний вызов"],["IF","Разделяет ветки по условию"],["Merge","Соединяет ветки"],["JSON","Формат обмена данными"],["Расписание","Запуск по времени"],["Credentials","Данные для подключения"]],"17":["Пульт агента",["Агент","Выбирает действия для цели"],["Инструмент","Доступная внешняя функция"],["Память","Сведения из прошлых шагов"],["Инструкция","Правила поведения"],["Лимит шагов","Защита от бесконечного цикла"],["Лог","История выполнения"],["Подтверждение","Разрешение человека"],["Тайм-аут","Лимит ожидания"]],"23":["Счётчик токенов",["Входные токены","Объём запроса"],["Выходные токены","Объём ответа"],["Тариф","Цена за единицу"],["Постоянные расходы","Не зависят от числа запросов"],["Переменные расходы","Меняются с объёмом"],["Экономия","Снижение затрат"],["Окупаемость","Когда вложения вернутся"],["Лимит бюджета","Предел расходов"]],"24":["Бюро требований",["ТЗ","Техническое задание"],["Сценарий","Действия пользователя"],["Интерфейс","Как системы взаимодействуют"],["Производительность","Сколько запросов за секунду"],["Доступность","Доля времени в работе"],["Тест-кейс","Вход и ожидаемый результат"],["Исключение","Нештатная ситуация"],["Версия","Редакция документа"]]},"a689d32dd5571574":{"6":["Разминка Python",["print","Вывод"],["str","Строка"],["len","Длина"],["if","Условие"],["for","Перебор"],["def","Объявление функции"],["return","Возврат результата"],["list","Список"]]},"de2e8fc5d1ac63c6":{"1":["Детектор терминов",["Промпт","Запрос к модели"],["Контекст","Сведения для ответа"],["Токен","Единица обработки текста"],["RAG","Генерация с найденными данными"],["LLM","Большая языковая модель"],["Фактчекинг","Проверка достоверности"],["Галлюцинация","Выдуманный факт"],["Шаблон","Повторяемая структура запроса"]]},"ffb7a34b1b2c4634":{"5":["Паспорт таблицы",["DataFrame","Таблица pandas"],["Series","Одномерный массив с метками"],["read_csv","Прочитать CSV"],["head()","Первые строки"],["tail()","Последние строки"],["shape","Число строк и столбцов"],["info()","Общая сводка типов"],["sort_values","Сортировка по значениям"]],"14":["Бюро преобразований",["astype","Сменить тип"],["to_datetime","Преобразовать в даты"],["timedelta","Промежуток времени"],["isna","Найти пропуски"],["fillna","Заполнить пропуски"],["dtypes","Типы столбцов"],["to_numeric","Преобразовать в числа"],["dt.year","Получить год"]],"18":["Точный отбор",["loc","Выбор по меткам"],["iloc","Выбор по позициям"],["index","Метки строк"],["columns","Имена столбцов"],["isin","Принадлежность списку"],["between","Вхождение в интервал"],["query","Отбор по строке условия"],["Маска","Массив логических значений"]],"23":["Чистая выборка",["duplicated","Найти дубликаты"],["drop_duplicates","Удалить повторы"],["dropna","Удалить строки с пропусками"],["fillna","Заменить пропуски"],["str.strip","Убрать пробелы по краям"],["str.lower","Перевести в нижний регистр"],["rename","Переименовать столбцы"],["replace","Заменить значения"]],"28":["Сортировочная станция",["cut","Разбить по границам"],["qcut","Разбить по квантилям"],["map","Сопоставить со словарём"],["apply","Применить функцию"],["unique","Список уникальных значений"],["nunique","Число разных значений"],["value_counts","Частоты категорий"],["groupby","Сгруппировать для расчёта"]]},"5ca11ea82259b85e":{"3":["Стыковка таблиц",["merge","Соединить по ключам"],["concat","Склеить вдоль оси"],["inner","Только совпавшие ключи"],["outer","Объединение всех ключей"],["left","Все ключи слева"],["right","Все ключи справа"],["axis 0","Добавить строки в concat"],["axis 1","Добавить столбцы в concat"]],"9":["Центр и разброс",["Среднее","Сумма, делённая на количество"],["Медиана","50-й процентиль"],["Мода","Самое частое значение"],["Размах","Максимум минус минимум"],["IQR","Третий квартиль минус первый"],["Дисперсия","Квадрат стандартного отклонения"],["Гистограмма","Частоты по интервалам"],["Boxplot","Ящик с усами"]],"13":["Сила связи",["Пирсон","Линейная связь"],["Спирмен","Корреляция рангов"],["+1","Идеальная положительная корреляция"],["−1","Идеальная отрицательная корреляция"],["0 по Пирсону","Нет линейной связи"],["scatter","Диаграмма рассеяния"],["corr()","Матрица корреляций"],["Выброс","Нетипичная точка"]],"18":["Галерея графиков",["bar","Сравнить категории столбцами"],["line","Динамика линией"],["heatmap","Кодирование значений цветом"],["hist","Распределение по интервалам"],["scatter","Точки для пар наблюдений"],["legend","Пояснение серий"],["xlabel","Подпись оси X"],["title","Заголовок графика"]],"21":["Конструктор сводки",["pivot_table","Сводная таблица"],["index","Группы по строкам"],["columns","Группы по столбцам"],["values","Что агрегируем"],["aggfunc","Как агрегируем"],["fill_value","Чем заполнить пустые ячейки"],["margins","Добавить итоги"],["mean","Вычислить среднее"]],"30":["Дело аналитика",["Гипотеза","Предположение для проверки"],["Наблюдение","Отдельный изучаемый объект"],["Признак","Характеристика объекта"],["Пропуск","Отсутствующее значение"],["Срез","Подмножество данных"],["Визуализация","Графическое представление"],["Ограничение","Граница применимости вывода"],["Рекомендация","Предложение дальнейших действий"]]}}

def games(course):
 from pathlib import Path
 deck=BLOCKS.get(course)
 if not deck:return ''
 source=Path(__file__).with_name('block-games.js').read_text()
 return '\n;'+source.replace('/*DECK*/null',json.dumps(deck,ensure_ascii=False).replace('<',r'\u003c'),1)

def bounds(course,index):
 first=0
 for last in sorted(map(int,BLOCKS.get(course,{}))):
  if index<=last:return first,last
  first=last+1
 return index,index

def early_submission(db,account,course,index,previous,start):
 # Only call on a validated completion inside the save transaction.
 if not module_policy.enabled(db,course):return None
 if not practice(course,index):return None
 row=db.execute('SELECT started FROM exercise_times WHERE account=? AND course=? AND exercise=?',(account,course,f'{index}-practice')).fetchone()
 if row is not None and time.time_ns()//1_000_000-row[0]>=PRACTICE_MS:return None
 if row is None:
  return response(start,{'error':'Перезагрузите страницу для запуска таймера.'},'422 Unprocessable Entity',[('X-Practice-Gate','1')])
 # A stale tab or a resumed session must never delete submitted answers.
 remaining=max(0,row[0]+PRACTICE_MS-time.time_ns()//1_000_000)
 return response(start,{'error':'Дождитесь окончания отсчёта. Прогресс сохранён.','remaining':remaining},
                 '422 Unprocessable Entity',[('X-Practice-Gate','1')])

def studio_rows(source):
 marker='<script id="studio-data" type="application/json">'
 if marker not in source:return []
 return json.loads(source.split(marker,1)[1].split('</script>',1)[0])['lessons']


def studio_file(path):
 if not path.is_file():return []
 info=path.stat()
 return _studio_file(path,info.st_mtime_ns,info.st_size)

@lru_cache(maxsize=8)
def _studio_file(path,mtime,size):
 with path.open('rb') as stream:
  if b'<!-- KAB205 Studio -->' not in stream.read(256):return []
 return studio_rows(path.read_text())
