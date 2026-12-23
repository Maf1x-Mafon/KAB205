"""Private course quizzes. A run keeps its own questions, timer and grading key."""
import json
from math import factorial
import secrets
import time
import sqlite3
from functools import lru_cache

import portal as p
from prompt_bank import QUESTIONS
import quiz_events
import quiz_cast
from quiz_format import Invalid, validate, parse, dump, normalize_answer

TITLE = 'Создание качественного промпта и декомпозиция рассуждений'
STUDENT = '/prompt-quiz'
HOST = '/admin/prompt-quiz'
ENGINE='/character-3d.v11.js'
ROUTES = (HOST, HOST+'/state', STUDENT, STUDENT+'/state', STUDENT+'/events', HOST+ENGINE, STUDENT+ENGINE)
BUILTIN = dict(id=0,revision=1,title=TITLE,minutes=15,questions=QUESTIONS)


@lru_cache(maxsize=1)
def safety_quiz():
    return dict(parse((p.ROOT/'classroom_safety.txt').read_text(encoding='utf-8')),id=-1,revision=1)


@lru_cache(maxsize=1)
def entry_quiz():
    return dict(parse((p.ROOT/'entry_quiz.txt').read_text(encoding='utf-8')),id=-2,revision=1)


def encoded(values):
    return json.dumps(values,ensure_ascii=False,separators=(',',':'))


def snapshot(quiz):
    items=quiz['questions']
    # Keep validation metadata small so polling and saving do not read all the images.
    rules=[dict(kind=q.get('kind','single'),n=len(q['options']),answer=q['correct']) for q in items]
    return quiz['title'],quiz['minutes'],len(items),encoded(items),encoded(rules)


def setup():
    with p.database() as db:
        db.execute('BEGIN IMMEDIATE')
        # Preserve any sessions that used the original fixed 15-minute constraint.
        cols = {r[1] for r in db.execute("PRAGMA table_info(prompt_rooms)")}
        legacy = bool(cols) and 'questions' not in cols
        if legacy:
            db.execute('ALTER TABLE prompt_entries RENAME TO prompt_entries_v1')
            db.execute('ALTER TABLE prompt_rooms RENAME TO prompt_rooms_v1')
        db.execute("""CREATE TABLE IF NOT EXISTS quiz_library(
            id INTEGER PRIMARY KEY AUTOINCREMENT, host TEXT NOT NULL, title TEXT NOT NULL,
            minutes INTEGER NOT NULL CHECK(minutes BETWEEN 1 AND 180),
            total INTEGER NOT NULL CHECK(total BETWEEN 1 AND 60), questions TEXT NOT NULL,
            revision INTEGER NOT NULL, updated INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS prompt_rooms(
            id INTEGER PRIMARY KEY, host TEXT NOT NULL, audience TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE, created INTEGER NOT NULL,
            started INTEGER, ends INTEGER, closed INTEGER, title TEXT NOT NULL,
            minutes INTEGER NOT NULL CHECK(minutes BETWEEN 1 AND 180),
            total INTEGER NOT NULL CHECK(total BETWEEN 1 AND 60), questions TEXT NOT NULL, grading TEXT NOT NULL,
            CHECK((started IS NULL AND ends IS NULL) OR
                  (started IS NOT NULL AND ends IS NOT NULL AND ends=started+minutes*60)))""")
        db.execute("""CREATE TABLE IF NOT EXISTS prompt_entries(
            room INTEGER NOT NULL REFERENCES prompt_rooms(id) ON DELETE CASCADE,
            account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
            joined INTEGER NOT NULL, answers TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0,
            submitted INTEGER, PRIMARY KEY(room,account))""")
        if legacy:
            db.execute("""INSERT INTO prompt_rooms
                SELECT id,host,audience,code,created,started,ends,closed,?,?,?,?,? FROM prompt_rooms_v1""",snapshot(BUILTIN))
            db.execute("""INSERT INTO prompt_entries(rowid,room,account,joined,answers,version,submitted)
                SELECT rowid,room,account,joined,answers,version,submitted FROM prompt_entries_v1""")
            db.execute("DROP TABLE prompt_entries_v1")
            db.execute("DROP TABLE prompt_rooms_v1")
        if 'display_order' not in {r[1] for r in db.execute('PRAGMA table_info(prompt_entries)')}:
            db.execute('ALTER TABLE prompt_entries ADD COLUMN display_order TEXT')
        # Existing runs retain their original whole-second timestamps.
        for table, fields in [('prompt_rooms', ('started_ms','closed_ms')),
                              ('prompt_entries', ('submitted_ms','finish_seq'))]:
            present={c[1] for c in db.execute(f'PRAGMA table_info({table})')}
            for field in fields:
                if field not in present:
                    db.execute(f'ALTER TABLE {table} ADD COLUMN {field} INTEGER')
        quiz_cast.setup(db)
        db.execute('CREATE INDEX IF NOT EXISTS quiz_by_host ON quiz_library(host,updated)')
        db.execute('CREATE INDEX IF NOT EXISTS prompt_by_host ON prompt_rooms(host,id)')
        db.execute('CREATE INDEX IF NOT EXISTS prompt_student ON prompt_entries(account,room)')
        db.execute("""CREATE TABLE IF NOT EXISTS prompt_limits(
            account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
            since INTEGER NOT NULL, failures INTEGER NOT NULL)""")


def status(r, now):
    if r['closed'] is not None or (r['ends'] is not None and now >= r['ends']):
        return 'closed'
    return 'waiting' if r['started'] is None else 'running'


def correct(a,rule):
    if a is None:return False
    if type(rule) is int:return a==rule
    expected=rule['answer']
    if rule['kind']=='multi':return sorted(a)==sorted(expected)
    if rule['kind']=='text':
        return normalize_answer(a) in {normalize_answer(x) for x in expected}
    return a==expected


def points(values, key):
    return sum(correct(a,b) for a,b in zip(values,key))



def orders(size, rng):
    """Balanced positions in batches of size, no repeat before all size! orders."""
    if size < 2:
        while True:
            yield list(range(size))
    # One representative per cyclic family starts with zero. Sample its tail
    # without replacement, lazily, even for a 60-question quiz.
    while True:
        symbols=list(range(size))
        rng.shuffle(symbols)
        left=factorial(size-1)
        swaps={}
        while left:
            pick=rng.randrange(left)
            left-=1
            code=swaps.get(pick,pick)
            swaps[pick]=swaps.get(left,left)
            swaps.pop(left,None)
            pool=list(range(1,size))
            base=[0]
            while pool:
                code,pos=divmod(code,len(pool))
                base.append(pool.pop(pos))
            for offset in rng.sample(range(size),size):
                yield [symbols[(x+offset)%size] for x in base]


def assign_layouts(db, room):
    """Persist once at start. Always grade in the author's canonical order."""
    items=json.loads(room['questions'])
    rng=secrets.SystemRandom()
    questions=orders(len(items),rng)
    choices=[orders(len(q['options']),rng) for q in items]
    users=db.execute('SELECT account FROM prompt_entries WHERE room=?',(room['id'],)).fetchall()
    rng.shuffle(users)
    for (uid,) in users:
        layout=[[index,next(choices[index])] for index in next(questions)]
        db.execute('UPDATE prompt_entries SET display_order=? WHERE room=? AND account=?',
                   (encoded(layout),room['id'],uid))


def display_answers(values, layout):
    if not layout:
        return values
    shown = []
    for index, options in layout:
        v = values[index]
        if type(v) is int:
            v = options.index(v)
        elif isinstance(v,list):
            v = sorted(options.index(i) for i in v)
        shown.append(v)
    return shown


def display_questions(items, layout):
    # Explicit allowlist. The browser never receives the grading key or permutations.
    if not layout:
        layout = [(i,range(len(q['options']))) for i,q in enumerate(items)]
    out = []
    for index, options in layout:
        q = items[index]
        item = {k:q[k] for k in ('text','kind','image') if k in q}
        item['options'] = [q['options'][i] for i in options]
        out.append(item)
    return out


def clean_answers(db,room,values):
    rules=json.loads(room['grading'])
    if not isinstance(values,list) or len(values)!=room['total']:
        raise Invalid('Проверьте количество ответов.')
    if any(type(r) is int for r in rules):
        # Runs opened before multiple-choice support used only single-choice indices.
        items=json.loads(db.execute('SELECT questions FROM prompt_rooms WHERE id=?',(room['id'],)).fetchone()[0])
        rules=[dict(kind='single',n=len(q['options'])) for q in items]
    layout = json.loads(room['display_order']) if room['display_order'] else None
    if layout:
        rules = [rules[index] for index, _ in layout]
    for i,(v,rule) in enumerate(zip(values,rules)):
        if v is None:continue
        kind=rule['kind']
        def option(j):return type(j) is int and 0<=j<rule['n']
        if kind=='single' and option(v):continue
        if kind=='multi' and isinstance(v,list) and len(v)<=rule['n'] and all(map(option,v)) and len(set(v))==len(v):
            values[i]=sorted(v) or None
            continue
        if kind=='text' and isinstance(v,str) and len(v)<=300 and not any(
                (ord(c)<32 and c not in '\r\n\t') or 0xd800<=ord(c)<=0xdfff for c in v):
            values[i]=v if v.strip() else None
            continue
        raise Invalid('Проверьте ответ на вопрос №'+str(i+1)+'.')
    if not layout:
        return values
    # Only validated display indices reach this mapping. Score in the author's order.
    canonical = [None]*len(layout)
    for value, (index, options) in zip(values,layout):
        if type(value) is int:
            value = options[value]
        elif isinstance(value,list):
            value = sorted(options[i] for i in value)
        canonical[index] = value
    return canonical


def number(val):
    if type(val) is not int or not 0<=val<2**63:
        raise Invalid('Выберите квиз.')
    return val


def fetch_quiz(db,host,ident,run=False):
    if type(ident) is int and ident==-2 and not run:
        return entry_quiz()
    if type(ident) is int and ident==-1 and not run:
        return safety_quiz()
    ident=number(ident)
    if ident==0 and not run:
        return BUILTIN
    query = ("SELECT title,minutes,questions FROM prompt_rooms WHERE id=? AND host=?" if run else
             "SELECT id,title,minutes,questions,revision FROM quiz_library WHERE id=? AND host=?")
    row=db.execute(query,(ident,host)).fetchone()
    if not row:
        raise Invalid('Квиз недоступен. Обновите список.')
    obj=dict(row)
    obj['questions']=json.loads(obj['questions'])
    return obj


def library(db,host,data,now):
    action=data['action']
    if action=='parse':
        return dict(quiz=parse(data.get('text')))
    if action in ('getQuiz','getRun'):
        obj=fetch_quiz(db,host,data.get('id'),action=='getRun')
        return dict(quiz=obj,txt=dump(obj))
    if action=='saveQuiz':
        raw=data.get('quiz')
        obj=validate(raw)
        values=(*snapshot(obj)[:4],now,host)
        if raw.get('id') is None:
            cur=db.execute("""INSERT INTO quiz_library(title,minutes,total,questions,updated,host,revision)
                VALUES(?,?,?,?,?,?,1)""",values)
            ident=cur.lastrowid
        else:
            ident=number(raw.get('id'))
            rev=number(raw.get('revision'))
            cur=db.execute("""UPDATE quiz_library SET title=?,minutes=?,total=?,questions=?,updated=?,revision=revision+1
                WHERE host=? AND id=? AND revision=?""",(*values,ident,rev))
            if not cur.rowcount:
                raise Invalid('Квиз уже изменён в другой вкладке или недоступен. Откройте его заново.')
        return dict(rooms(db,host,now),savedId=ident)
    if action=='removeQuiz':
        cur=db.execute("DELETE FROM quiz_library WHERE host=? AND id=? AND revision=?",
                       (host,number(data.get('id')),number(data.get('revision'))))
        if not cur.rowcount:
            raise Invalid('Квиз уже изменён или недоступен. Обновите список.')
        return rooms(db,host,now)


def standings(db, room, phase, *, with_profiles=True):
    """One result order for the host and the participant's private final view."""
    final=phase=='closed' and room['started'] is not None
    key=json.loads(room['grading'])
    ranked=[]
    rest=[]
    if final:
        start=room['started_ms'] if room['started_ms'] is not None else room['started']*1000
        stop=room['closed_ms'] if room['closed_ms'] is not None else (room['closed'] or room['ends'])*1000
    for row in db.execute("""SELECT r.name,r.group_code,e.answers,e.submitted,e.account,e.cast_look,
        e.submitted_ms,e.finish_seq,e.joined,e.rowid AS join_seq FROM prompt_entries e
        JOIN accounts a ON a.id=e.account JOIN roster r ON r.id=a.roster_id
        WHERE e.room=? ORDER BY r.group_code,r.name,e.account""",(room['id'],)):
        uid=row['account']
        values=json.loads(row['answers'])
        auto=row['submitted'] is None
        done=not auto or final
        count=len(values)-values.count(None)
        result=dict(count=count,done=done,score=points(values,key) if done else None)
        if with_profiles:
            result.update(name=row['name'],group=row['group_code'],look=quiz_cast.costume(uid,row['cast_look']))
        if not final or not count:
            rest.append((uid,result))
            continue
        finish=stop if auto else (row['submitted_ms'] if row['submitted_ms'] is not None else row['submitted']*1000)
        elapsed=max(0,finish-start)
        minutes,remaining=divmod(elapsed,60000)
        seconds=remaining//1000
        label=f'{minutes:02d}:{seconds:02d}'
        result.update(elapsedMs=elapsed,timeLabel=label,auto=auto)
        # Exact ties: accepted submit sequence, then original lobby order for
        # automatic submissions and historical entries with no finer clock.
        order=(-result['score'],elapsed,auto,row['finish_seq'] or 0,row['joined'],row['join_seq'])
        ranked.append((order,uid,result))
    board=[]
    for rank,(_,uid,result) in enumerate(sorted(ranked,key=lambda item:item[0]),1):
        result['rank']=rank
        board.append((uid,result))
    return board+rest


def rooms(db, host, now):
    result = []
    groups = [r[0] for r in db.execute("SELECT code FROM cohorts ORDER BY year,track,code")]
    quizzes = [dict(r) for r in db.execute("""SELECT id,revision,title,minutes,total FROM quiz_library
        WHERE host=? ORDER BY updated DESC,id DESC""",(host,))]
    for preset in (entry_quiz(),safety_quiz(),BUILTIN):
        quizzes.append(dict(id=preset['id'],revision=1,title=preset['title'],minutes=preset['minutes'],total=len(preset['questions'])))
    for r in db.execute('''SELECT id,audience,code,created,started,ends,closed,started_ms,closed_ms,title,minutes,total,grading
                          FROM prompt_rooms WHERE host=? ORDER BY id DESC''',(host,)):
        phase = status(r, now)
        students=[entry for _,entry in standings(db,r,phase)]
        result.append(dict(id=r['id'],group=r['audience'],code=r['code'],status=phase,
                           title=r['title'],minutes=r['minutes'],total=r['total'],
                           created=r['created'],started=r['started'],ends=r['ends'],
                           closed=(r['closed'] or r['ends']) if phase=='closed' else None,
                           students=students))
    return dict(now=now,groups=groups,rooms=result,quizzes=quizzes)


def manage(db, host, data, now, stamp=None):
    action = data.get('action')
    if action=='create':
        group = data.get('group')
        if not isinstance(group,str) or (group and not db.execute('SELECT 1 FROM cohorts WHERE code=?',(group,)).fetchone()):
            raise Invalid('Выберите группу.')
        if db.execute('SELECT 1 FROM prompt_rooms WHERE host=? AND closed IS NULL AND (ends IS NULL OR ends>?)',(host,now)).fetchone():
            raise Invalid('Сначала закройте текущее лобби.')
        quiz=fetch_quiz(db,host,data.get('quizId',0))
        if number(data.get('revision',1))!=quiz['revision']:
            raise Invalid('Квиз изменился. Выберите актуальную версию.')
        while True:
            code = str(100000+secrets.randbelow(900000))
            if not db.execute('SELECT 1 FROM prompt_rooms WHERE code=?',(code,)).fetchone():
                break
        db.execute("""INSERT INTO prompt_rooms(host,audience,code,created,title,minutes,total,questions,grading)
                      VALUES(?,?,?,?,?,?,?,?,?)""",(host,group,code,now,*snapshot(quiz)))
        return
    ident = data.get('id')
    if type(ident) is not int or not 0<ident<2**63:
        raise Invalid('Выберите лобби.')
    row = db.execute('SELECT * FROM prompt_rooms WHERE host=? AND id=?',(host,ident)).fetchone()
    if not row or status(row,now)=='closed':
        raise Invalid('Лобби недоступно или уже завершено.')
    if action=='start' and status(row,now)=='waiting':
        if not db.execute("SELECT 1 FROM prompt_entries WHERE room=?", (ident,)).fetchone():
            raise Invalid('Дождитесь хотя бы одного студента.')
        assign_layouts(db,row)
        db.execute("UPDATE prompt_rooms SET started=?,ends=?,started_ms=? WHERE id=?",
                   (now,now+row['minutes']*60,stamp,ident))
    elif action=='close':
        db.execute("UPDATE prompt_rooms SET closed=?,closed_ms=? WHERE id=?", (now,stamp,ident))
    else:
        raise Invalid('Действие недоступно.')


def current(db, student):
    return db.execute("""SELECT r.id,r.started,r.ends,r.closed,r.started_ms,r.closed_ms,r.title,r.minutes,r.total,r.grading,r.code,
        e.answers,e.version,e.submitted,e.display_order,e.confirmed,e.cast_look FROM prompt_entries e
        JOIN prompt_rooms r ON r.id=e.room WHERE e.account=?
        ORDER BY e.joined DESC,e.rowid DESC LIMIT 1""",(student['account_id'],)).fetchone()


def student_view(db, student, now, known=None):
    r = current(db, student)
    uid=student['account_id']
    result = dict(now=now,unlocks=quiz_cast.unlocked(db,uid),look=quiz_cast.current(db,uid),name=student['name'],group=student['group_code'],status='idle',
                  events=quiz_events.events(db,student['account_id'],now))
    if r is None:
        return result
    phase = status(r, now)
    values = json.loads(r['answers'])
    result.update(id=r['id'],status=phase,ends=r['ends'],started=r['started'],submitted=r['submitted'],
                  count=len(values)-values.count(None),title=r['title'],minutes=r['minutes'],total=r['total'])
    if phase=='waiting':
        result['players']=quiz_cast.participants(db,r['id'],uid)
    layout = json.loads(r['display_order']) if r['display_order'] else None
    if r['started'] is not None:
        # Reveal only the verdict on immutable answers, in this student's display order.
        rules=json.loads(r['grading'])
        final=phase=='closed'
        verdicts={}
        for pos in range(len(values)):
            if not final and not r['confirmed'] & (1<<pos):continue
            orig=layout[pos][0] if layout else pos
            if values[orig] is not None:
                verdicts[pos]=correct(values[orig],rules[orig])
        result['verdicts']=verdicts
        if final:
            result['runLook']=quiz_cast.costume(uid,r['cast_look'])
    if phase=='running' and r['submitted'] is None:
        result.update(answers=display_answers(values,layout),version=r['version'])
        if known==str(r['id']):
            result['unchangedQuestions']=True
        else:
            raw=db.execute("SELECT questions FROM prompt_rooms WHERE id=?",(r['id'],)).fetchone()[0]
            result['questions']=display_questions(json.loads(raw),layout)
    elif phase=='closed' and r['started'] is not None:
        result.update(score=points(values,rules))
        if result['count']:
            for account,entry in standings(db,r,phase,with_profiles=False):
                if account==uid:
                    result.update({k:entry[k] for k in ('rank','elapsedMs','timeLabel','auto')})
                    break
    return result


def participate(db, student, data, now, stamp=None):
    uid = student['account_id']
    r = current(db, student)
    action = data.get('action')
    if action=='wardrobe':
        quiz_cast.save(db,uid,data.get('look'),now)
        return
    if action=='joinEvent':
        event=number(data.get('id'))
        if r and status(r,now)!='closed':
            if r['id']==event:return
            raise Invalid('Вы уже участвуете в другом лобби.')
        room=db.execute("""SELECT id,total FROM prompt_rooms WHERE id=? AND audience=? AND audience<>''
            AND started IS NULL AND closed IS NULL""",(event,student['group_code'])).fetchone()
        if not room:raise Invalid('Приглашение недоступно. После старта вход закрыт.')
        db.execute('INSERT INTO prompt_entries(room,account,joined,answers,cast_look) VALUES(?,?,?,?,?)',
                   (event,uid,now,encoded([None]*room['total']),encoded(quiz_cast.current(db,uid))))
        return
    if action=='join':
        code = data.get('code')
        if not isinstance(code,str) or len(code)!=6 or not code.isascii() or not code.isdigit():
            raise Invalid('Введите шестизначный код.')
        if r and status(r,now)!='closed':
            if r['code']==code:
                return
            raise Invalid('Вы уже участвуете в другом лобби.')
        failures = db.execute('SELECT * FROM prompt_limits WHERE account=?',(uid,)).fetchone()
        if failures and failures['since']+60>now and failures['failures']>=6:
            raise Invalid('Слишком много попыток. Подождите минуту.')
        room = db.execute("""SELECT id,total FROM prompt_rooms WHERE code=?
            AND started IS NULL AND closed IS NULL""",(code,)).fetchone()
        if not room:
            db.execute("""INSERT INTO prompt_limits VALUES(?,?,1) ON CONFLICT(account) DO UPDATE SET
                since=CASE WHEN since<=?-60 THEN ? ELSE since END,
                failures=CASE WHEN since<=?-60 THEN 1 ELSE failures+1 END""",(uid,now,now,now,now))
            raise Invalid('Проверьте код. После старта вход закрыт.')
        db.execute("DELETE FROM prompt_limits WHERE account=?",(uid,))
        db.execute('INSERT INTO prompt_entries(room,account,joined,answers,cast_look) VALUES(?,?,?,?,?)',
                   (room[0],uid,now,encoded([None]*room[1]),encoded(quiz_cast.current(db,uid))))
        return
    if not r or type(data.get('id')) is not int or r['id']!=data['id']:
        raise Invalid('Обновите страницу, чтобы вернуться к квизу.')
    if action=='leave' and status(r,now)=='waiting':
        db.execute('DELETE FROM prompt_entries WHERE room=? AND account=?',(r['id'],uid))
        return
    if action not in ('save','submit','confirmAnswer') or status(r,now)!='running' or r['submitted'] is not None:
        raise Invalid('Приём ответов закрыт.')
    if type(data.get('version')) is not int or data['version']!=r['version']:
        raise Invalid('Ответы изменились в другой вкладке. Загрузили последнюю версию.')
    values = clean_answers(db,r,data.get('answers'))
    layout=json.loads(r['display_order']) if r['display_order'] else None
    confirmed=r['confirmed']
    if confirmed:
        saved=json.loads(r['answers'])
        for pos in range(len(values)):
            orig=layout[pos][0] if layout else pos
            if confirmed & (1<<pos) and saved[orig]!=values[orig]:
                raise Invalid('Подтверждённый ответ изменить нельзя.')
    if action=='confirmAnswer':
        pos=data.get('position')
        if type(pos) is not int or not 0<=pos<len(values) or confirmed & (1<<pos):
            raise Invalid('Вопрос уже проверен или недоступен.')
        if values[layout[pos][0] if layout else pos] is None:
            raise Invalid('Сначала дайте ответ.')
        confirmed|=1<<pos
    submitted=finished=seq=None
    if action=='submit':
        # BEGIN IMMEDIATE serializes acceptance, even within one millisecond.
        submitted,finished=now,stamp
        seq=db.execute('SELECT coalesce(max(finish_seq),0)+1 FROM prompt_entries WHERE room=?',
                       (r['id'],)).fetchone()[0]
    db.execute("""UPDATE prompt_entries SET answers=?,version=version+1,submitted=?,confirmed=?,
        submitted_ms=?,finish_seq=? WHERE room=? AND account=?""",
        (json.dumps(values),submitted,confirmed,finished,seq,r['id'],uid))


def api(env,start,host,student):
    def send(result,code='200 OK'):
        return p.response(start,json.dumps(result,ensure_ascii=False),code,'application/json; charset=utf-8',headers=[('Cache-Control','private, no-store')])
    data = None
    if env['REQUEST_METHOD']=='POST':
        import community
        if not community.allowed_origin(env) or env.get('CONTENT_TYPE','').split(';')[0]!='application/json':
            return send(dict(error='Обновите страницу.'),'403 Forbidden')
        try:
            size = int(env.get('CONTENT_LENGTH',''))
            if not 0<size<=(5*1024*1024 if host else 128*1024):
                raise ValueError()
            data = json.loads(env['wsgi.input'].read(size).decode())
            if not isinstance(data,dict):
                raise ValueError()
        except (ValueError,RecursionError):
            return send(dict(error='Неверный запрос.'),'400 Bad Request')
    try:
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE' if data is not None else 'BEGIN')
            stamp=time.time_ns()//1_000_000
            now=stamp//1000
            known=env.get('HTTP_X_QUIZ_ROOM','')
            if data is not None:
                known=str(data['known']) if type(data.get('known')) is int else ''
                try:
                    if host:
                        if data.get('action') in ('parse','getQuiz','getRun','saveQuiz','removeQuiz'):
                            return send(library(db,host,data,now))
                        manage(db,host,data,now,stamp)
                    else:
                        participate(db,student,data,now,stamp)
                except Invalid as e:
                    # Failed code attempts must also count toward the per-account limit.
                    return send(dict(error=str(e)),'409 Conflict')
            result = rooms(db,host,now) if host else student_view(db,student,now,known)
        return send(result)
    except sqlite3.OperationalError as e:
        if 'locked' not in str(e):
            raise
        return send(dict(error='Сервер занят. Повторите через несколько секунд.'),'503 Service Unavailable')


def route(env,start):
    import management,owner_accounts
    path = env['PATH_INFO']
    staff = path.startswith('/admin/')
    domain = env.get('HTTP_HOST','').lower()
    if domain not in (('admin.kab205.test',) if staff else ('kab205.test','www.kab205.test')):
        return p.response(start,'','404 Not Found')
    if env['REQUEST_METHOD'] not in ('GET','POST'):
        return p.response(start,'','405 Method Not Allowed')
    host = student = None
    if staff:
        ident = management.identity(env)
        profile = owner_accounts.profile(ident['login']) if ident else None
        if profile and not profile['disabled'] and profile['role'] in ('owner','teacher','admin'):
            host = ident['login']
    else:
        student = p.user_for(p.get_cookie(env))
    is_api = path.endswith(('/state','/events'))
    if not (host or student):
        if is_api:
            return p.response(start,'{}','403 Forbidden','application/json')
        return p.redirect(start,'/login') if not staff else p.response(start,'Доступ закрыт.','403 Forbidden')
    if path in (STUDENT+ENGINE,HOST+ENGINE):
        if env['REQUEST_METHOD']!='GET':
            return p.response(start,'','405 Method Not Allowed')
        return p.response(start,engine(),content_type='application/javascript; charset=utf-8',
                       headers=[('Cache-Control','private, max-age=86400')])
    if path==STUDENT+'/events':
        if env['REQUEST_METHOD']!='GET':return p.response(start,'','405 Method Not Allowed')
        return p.response(start,encoded(dict(html=quiz_events.cards(student['account_id']))),
                          content_type='application/json; charset=utf-8',headers=[('Cache-Control','private, no-store')])
    actor=p.digest('quiz-view:'+('host:'+host if staff else 'student:'+str(student['account_id'])))[:24]
    if is_api:
        # A stale tab must not reuse another account's shuffle or overwrite its work.
        if env.get('HTTP_X_QUIZ_ACTOR',actor)!=actor:
            return p.response(start,'{}','412 Precondition Failed','application/json')
        return api(env,start,host,student)
    if env['REQUEST_METHOD']!='GET':
        return p.response(start,'','405 Method Not Allowed')
    title = 'Квиз' if staff else 'Подключиться к квизу'
    def read(name):
        return (p.ROOT/name).read_text()
    assets = 'quiz_editor.css' if staff else 'quiz_student.css'
    entry = 'prompt_host.js' if staff else 'prompt_student.js'
    cast_css=read('character_art.css')+read('podium.css')+('' if staff else read('closet.css'))
    cast_js=read('character_art.js')+';\n'+read('podium.js')+';\n'+('' if staff else read('closet.js'))
    editor = '<script>'+read('quiz_editor.js')+'</script>' if staff else ''
    body = f"""<main id="pq" class="catalog">
    <style>{read('prompt_lobby.css')}{read(assets)}{cast_css}</style>
    <a class="pq-back" href="/modules">← К модулям</a>
    <div class="pq-kicker"></div>
    <h1>{title}</h1>
    <div id="pq-notice" role="status"></div>
    <div id="pq-view"><p>Загрузка…</p></div>
    <script>{read('prompt_api.js')}\nwindow.PQ.actor="{actor}";</script><script>{cast_js}</script>{editor}
    <script>{read(entry)}</script><script defer src="{path+ENGINE}"></script></main>"""
    def quiz_headers(status, headers):
        # Allow just the locally hosted renderer on this page, on either portal port.
        source=' '.join('https://'+domain+port+path+ENGINE for port in ('',':2053'))
        return start(status,[(k,v.replace("script-src 'unsafe-inline';","script-src 'unsafe-inline' "+source+";")
                       if k.lower()=='content-security-policy' else v) for k,v in headers])
    return p.response(quiz_headers,p.page(title,body))


@lru_cache(maxsize=1)
def engine():
    return b';\n'.join((p.ROOT/name).read_bytes()
                  for name in ('three-160.js','body3d.js','head3d.js','quiz3d.js'))


def catalog(body, who):
    staff = who[0]=='staff'
    label = 'Квиз' if staff else 'Подключиться к квизу'
    path = HOST if staff else STUDENT
    if not staff:body=quiz_events.inject(body,who[1])
    shortcut = f"""<a class="button quiz-link" href="{path}">{label}</a>"""
    for heading in ('<h1>Выберите курс</h1>', '<h1>Учебные модули</h1>'):
        if heading in body:
            return body.replace(heading, '<div class="quiz-heading">'+heading+shortcut+'</div>'+SHORTCUT_STYLE,1)
    return body


SHORTCUT_STYLE="""<style>
main.catalog .quiz-heading{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;
    gap:12px 20px;margin:0 0 20px}
main.catalog .quiz-heading h1{margin:0!important}
html[data-theme] main.catalog .quiz-heading a.quiz-link{display:inline-flex!important;align-items:center;
    justify-content:center;min-height:46px;padding:10px 22px!important;font-weight:700;line-height:1.35;
    font-size:1rem!important;margin:0!important;border-radius:13px;width:auto!important;min-width:110px;
    text-decoration:none;white-space:normal;max-width:100%}
@media(max-width:520px){html[data-theme] main.catalog.student-dashboard .quiz-heading a.quiz-link{width:100%!important}}
</style>"""
