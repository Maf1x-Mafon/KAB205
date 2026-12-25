"""Curriculum boundaries shared by catalog, lesson routes, disk and reports."""
import csv, html, io, re, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import parse_qs, quote
from html import escape as h
import portal as p

LINUX = 'b2604ac001000001'
MOSCOW = ZoneInfo('Europe/Moscow')
_current = None

def period(today=None):
    today = today or datetime.now(MOSCOW).date()
    return today.year - int(today.month < 8)

def setup():
    with p.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cohorts(
            code TEXT PRIMARY KEY REFERENCES groups(code), track TEXT NOT NULL,
            year INTEGER NOT NULL CHECK(year BETWEEN 1 AND 3), period INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS subjects(
            id INTEGER PRIMARY KEY, track TEXT NOT NULL, year INTEGER NOT NULL CHECK(year BETWEEN 1 AND 3),
            code TEXT NOT NULL, title TEXT NOT NULL, UNIQUE(track,year,code));
        CREATE TABLE IF NOT EXISTS syllabus(
            module TEXT PRIMARY KEY, subject INTEGER NOT NULL REFERENCES subjects(id));
        CREATE TABLE IF NOT EXISTS student_moves(
            id INTEGER PRIMARY KEY, roster_id INTEGER, src TEXT, dst TEXT, actor TEXT, changed INTEGER DEFAULT(unixepoch()));
        CREATE TABLE IF NOT EXISTS winter_audience(
            id INTEGER PRIMARY KEY CHECK(id=1), students INTEGER NOT NULL, teachers INTEGER NOT NULL);
        INSERT OR IGNORE INTO winter_audience VALUES(1,1,1);
        """)
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM subjects LIMIT 1').fetchone():
            db.execute("INSERT INTO subjects VALUES(1,'ИИ',1,'ДУП.01 09.02.13','Практическая подготовка по технологии выполнения работ по составлению и тестированию промптов для ИИ решений')")
            db.execute("INSERT INTO subjects VALUES(2,'ИС',2,'ОП.01','Операционные системы, среды и архитектура операционных средств')")
            db.execute("INSERT INTO cohorts SELECT code,'ИИ',1,2026 FROM groups")
            db.execute("INSERT INTO syllabus VALUES('python',1)")
            db.execute("INSERT INTO syllabus SELECT id,1 FROM extra_courses")
            for group in ('25ИС2-2','25ИС2-3','25ИС2-5'):
                create_group(db,group,'ИС',2,2026)
            import linux_checks
            db.execute('INSERT INTO extra_courses VALUES(?,?,?,1,?)',(LINUX,'Основы Linux и настройка служб','60 минут · 6 видео, теория и тренажёр Ubuntu 26.04. Дистрибутивы, файлы, права, пакеты, сеть и SSH.',linux_checks.TOTAL))
            db.execute('INSERT INTO syllabus VALUES(?,2)',(LINUX,))
            import os_lab
            os_lab.register(db)
            db.execute('UPDATE extra_courses SET visible=0')
    refresh()
    roll(force=True)

def refresh():
    with p.database() as db:
        p.GROUPS=tuple(r[0] for r in db.execute('SELECT code FROM cohorts ORDER BY track,year,code'))

def promote(db,year):
    return db.execute('UPDATE cohorts SET year=min(3,year+?-period),period=? WHERE period<?',(year,year,year)).rowcount

def roll(force=False):
    global _current
    target=period()
    if force or target!=_current:
        with p.database() as db:
            promote(db,target)
        _current=target

def create_group(db,group,track,year,start=None):
    if not re.fullmatch(r'[А-ЯЁA-Z0-9][А-ЯЁA-Z0-9_-]{1,23}',group):
        raise ValueError('Код группы должен содержать от 2 до 24 букв, цифр или дефисов.')
    if year not in (1,2,3) or not db.execute('SELECT 1 FROM subjects WHERE track=?',(track,)).fetchone():
        raise ValueError('Выберите направление и курс.')
    db.execute('INSERT INTO groups VALUES(?)',(group,))
    db.execute('INSERT INTO cohorts VALUES(?,?,?,?)',(group,track,year,start or period()))

def assignments(db):
    return {r['code']:dict(r) for r in db.execute('SELECT * FROM cohorts ORDER BY track,year,code')}

def mapping(db):
    return {r['module']:dict(r) for r in db.execute('SELECT s.*,m.module FROM subjects s JOIN syllabus m ON m.subject=s.id')}

def module_label(subject=None):
    """Metadata for one authorized card. Filter options come from visible cards."""
    if subject is None:
        with p.database() as db:
            subject=mapping(db).get('python')
    if not subject:
        return ''
    year=int(subject['year'])
    code=h(subject['code'],quote=True)
    label=f"{h(subject['track'])} · {year} курс · {code}"
    return f'<span data-course-year="{year}" data-subject-code="{code}">{label}</span> · '

def curriculum(db):
    return {g: set() if not modules else set(modules.split(',')) for g,modules in db.execute("""
        SELECT c.code,group_concat(m.module) FROM cohorts c
        LEFT JOIN subjects s ON s.track=c.track AND s.year=c.year
        LEFT JOIN syllabus m ON m.subject=s.id GROUP BY c.code""")}

def account_modules(db,account):
    return {r[0] for r in db.execute("""SELECT m.module FROM accounts a JOIN roster r ON r.id=a.roster_id
        JOIN cohorts c ON c.code=r.group_code JOIN subjects s ON s.track=c.track AND s.year=c.year
        JOIN syllabus m ON m.subject=s.id WHERE a.id=?""",(account,))}

def badge(group):
    with p.database() as db:
        row=db.execute('SELECT track,year FROM cohorts WHERE code=?',(group,)).fetchone()
    return f'{row[0]} · {row[1]} курс' if row else ''

def relevant(module):
    with p.database() as db:
        return [g for g,mods in curriculum(db).items() if module in mods]

def role(active):
    import owner_accounts
    staff=owner_accounts.profile(active['login']) if active else None
    return staff['role'] if staff and not staff['disabled'] else ''

# Group operations are separate from global curriculum edits.
PLAN_MANAGERS = ('owner', 'admin')
GROUP_MANAGERS = (*PLAN_MANAGERS, 'teacher')

def tools(active):
    r=role(active)
    if r not in GROUP_MANAGERS:return ''
    detail='Курсы, дисциплины, импорт и перевод' if r in PLAN_MANAGERS else 'Создание групп, импорт списков и перевод студентов'
    links=f'<a class="settings-destination" href="/admin/academics"><span>+</span><h2>Направления и группы</h2><p>{detail}</p></a>'
    if r in ('teacher','admin'):
        links+='<a class="settings-destination" href="/admin/students?view=password"><span>03</span><h2>Смена пароля студента</h2><p>Найти студента и сразу установить новый пароль</p></a>'
    return links

def move(db,ident,dest,actor,expected=None):
    row=db.execute('SELECT group_code FROM roster WHERE id=?',(ident,)).fetchone()
    if not row or expected is not None and row[0]!=expected:
        raise ValueError('Состав группы изменился. Обновите страницу.')
    if row[0]==dest:return
    if not db.execute("""SELECT 1 FROM cohorts a JOIN cohorts b ON a.track=b.track AND a.year=b.year
                          WHERE a.code=? AND b.code=?""",(row[0],dest)).fetchone():
        raise ValueError('Параллель должна совпадать по направлению и курсу.')
    if db.execute("""SELECT 1 FROM roster WHERE group_code=?
                     AND search_name=(SELECT search_name FROM roster WHERE id=?)""",(dest,ident)).fetchone():
        raise ValueError('В выбранной группе уже есть студент с таким же полным именем. Перевод отменён.')
    db.execute('UPDATE roster SET group_code=? WHERE id=?',(dest,ident))
    db.execute('INSERT INTO student_moves(roster_id,src,dst,actor) VALUES(?,?,?,?)',(ident,row[0],dest,actor))

def options(rows,selected=None):
    return ''.join(f'<option value="{h(str(key))}"{" selected" if str(key)==str(selected) else ""}>{h(label)}</option>' for key,label in rows)

def subjects(db):
    return [(v['id'],f"{v['track']} · {v['year']} курс · {v['code']} — {v['title']}") for v in db.execute('SELECT * FROM subjects ORDER BY track,year,code')]

def picker(selected=None):
    with p.database() as db:
        return '<label>Дисциплина<select style="width:100%;max-width:100%" required name="subject"><option value="">Выберите дисциплину</option>'+options([(v,t.split(' — ')[0]) for v,t in subjects(db)],selected)+'</select></label>'

def assign(db,ident,subject):
    if not db.execute('SELECT 1 FROM subjects WHERE id=?',(subject,)).fetchone():raise ValueError('Выберите дисциплину.')
    db.execute('INSERT INTO syllabus VALUES(?,?) ON CONFLICT(module) DO UPDATE SET subject=excluded.subject',(ident,subject))

def fields(env,limit=8192):
    size=int(env.get('CONTENT_LENGTH') or 0)
    if not 0<size<=limit:raise ValueError('Проверьте размер данных.')
    return {k:v[0] for k,v in parse_qs(env['wsgi.input'].read(size).decode(),max_num_fields=40).items()}


def sequence(db,mid):
    return [r[0] for r in db.execute('''SELECT m.module FROM syllabus m
        LEFT JOIN extra_courses c ON c.id=m.module
        WHERE m.subject=(SELECT subject FROM syllabus WHERE module=?) AND (m.module='python' OR c.id IS NOT NULL)
        ORDER BY c.rowid''',(mid,))]

def number(db,mid):
    order=sequence(db,mid)
    return order.index(mid)+1 if mid in order else 1
