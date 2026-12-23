"""Two independent attendance periods per lesson, all boundaries in server time."""
import calendar
import datetime as dt
import json
import logging
import re
import sqlite3
import threading
import time
from urllib.parse import parse_qs, quote

import portal as p

MSK = dt.timezone(dt.timedelta(hours=3))
PATH = '/admin/attendance'
PULSE = '/account-ui/attendance-pulse'
ROLES = ('owner', 'admin', 'teacher')
LOG = logging.getLogger(__name__)
AUTO_SECONDS = 3600
CLASS_SECONDS = 5400
_wake = threading.Event()


def setup():
    with p.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS attendance_pairs(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          cohort TEXT NOT NULL REFERENCES cohorts(code),
          starts INTEGER NOT NULL, middle INTEGER NOT NULL, ends INTEGER NOT NULL,
          topic TEXT NOT NULL, opened_by TEXT NOT NULL, created INTEGER NOT NULL,
          closed INTEGER, closed_by TEXT,
          CHECK(starts < middle AND middle < ends AND middle-starts=ends-middle)
        );
        CREATE INDEX IF NOT EXISTS attendance_calendar ON attendance_pairs(cohort,starts,ends);
        CREATE TABLE IF NOT EXISTS attendance_reports(
          pair INTEGER PRIMARY KEY REFERENCES attendance_pairs(id) ON DELETE CASCADE,
          processed INTEGER NOT NULL, messages INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS attendance_roll(
          pair INTEGER NOT NULL REFERENCES attendance_pairs(id) ON DELETE CASCADE,
          student INTEGER NOT NULL REFERENCES roster(id) ON DELETE CASCADE,
          joined INTEGER NOT NULL, departed INTEGER,
          seen1 INTEGER, seen2 INTEGER,
          override1 TEXT CHECK(override1 IN ('present','absent')),
          override2 TEXT CHECK(override2 IN ('present','absent')),
          PRIMARY KEY(pair,student)
        );
        CREATE INDEX IF NOT EXISTS attendance_student ON attendance_roll(student,pair);
        CREATE TABLE IF NOT EXISTS attendance_edits(
          id INTEGER PRIMARY KEY, pair INTEGER NOT NULL, student INTEGER NOT NULL,
          half INTEGER NOT NULL CHECK(half IN (1,2)), previous TEXT NOT NULL,
          choice TEXT NOT NULL, actor TEXT NOT NULL, changed INTEGER NOT NULL,
          FOREIGN KEY(pair,student) REFERENCES attendance_roll(pair,student) ON DELETE CASCADE
        );
        -- Keep the roster of closed pairs intact on transfers. A later enrolment
        -- must not generate an absence for a finished class.
        CREATE TRIGGER IF NOT EXISTS attendance_new AFTER INSERT ON roster BEGIN
          INSERT OR IGNORE INTO attendance_roll(pair,student,joined)
            SELECT id, NEW.id, unixepoch() FROM attendance_pairs
            WHERE cohort=NEW.group_code AND closed IS NULL AND ends>unixepoch();
        END;
        CREATE TRIGGER IF NOT EXISTS attendance_transfer AFTER UPDATE OF group_code ON roster
        WHEN OLD.group_code <> NEW.group_code BEGIN
          UPDATE attendance_roll SET departed=unixepoch() WHERE student=OLD.id AND pair IN (
            SELECT id FROM attendance_pairs WHERE cohort=OLD.group_code AND starts<=unixepoch()
            AND ends>unixepoch() AND closed IS NULL);
          DELETE FROM attendance_roll WHERE student=OLD.id AND pair IN (
            SELECT id FROM attendance_pairs WHERE cohort=OLD.group_code
            AND starts>unixepoch() AND closed IS NULL);
          INSERT INTO attendance_roll(pair,student,joined)
            SELECT id, NEW.id, unixepoch() FROM attendance_pairs
            WHERE cohort=NEW.group_code AND closed IS NULL AND ends>unixepoch()
            ON CONFLICT(pair,student) DO UPDATE SET departed=NULL, joined=excluded.joined;
        END;
        """)


def stamp(ts):
    return dt.datetime.fromtimestamp(ts, MSK).isoformat(timespec='seconds')[:19]


def month_range(value):
    if not isinstance(value, str) or not re.fullmatch(r'20[0-9]{2}-(0[1-9]|1[0-2])', value):
        raise Invalid('Выберите месяц в календаре.')
    first = dt.datetime.fromisoformat(value+'-01').replace(tzinfo=MSK)
    ts = int(first.timestamp())
    return ts, ts + calendar.monthrange(first.year, first.month)[1] * 86400


class Invalid(Exception):
    def __init__(self, message, status='400 Bad Request'):
        super().__init__(message)
        self.status = status


def cutoff(pair):
    stop=min(pair['starts']+AUTO_SECONDS,pair['ends'])
    return min(pair['closed'],stop) if pair['closed'] is not None else stop


def phase(pair, now):
    if now >= cutoff(pair):
        return 'closed', 0
    if now < pair['starts']:
        return 'planned', 0
    return 'open', 1 if now < pair['middle'] else 2


def cell(pair, row, half, now):
    if row is None:
        return 'na'
    manual = row['override'+str(half)]
    if manual:
        return 'manual-'+manual
    if row['seen'+str(half)] is not None:
        return 'present'
    start, stop = (pair['starts'],pair['middle']) if half == 1 else (pair['middle'],pair['ends'])
    if row['joined'] >= min(stop,pair['starts']+AUTO_SECONDS) or (row['departed'] is not None and row['departed']<=start):
        return 'na'
    if cutoff(pair) <= start:
        return 'skip'
    return 'absent' if now >= min(stop,cutoff(pair)) else 'pending'


def allowed_group(db, group):
    if not isinstance(group, str) or not db.execute('SELECT 1 FROM cohorts WHERE code=?',(group,)).fetchone():
        raise Invalid('Группа не найдена.', '404 Not Found')


def state(db, group, month, now):
    lo, hi = month_range(month)
    groups = [dict(g) for g in db.execute("""
        SELECT c.code,c.track,c.year,count(r.id) AS size,
        EXISTS(SELECT 1 FROM attendance_pairs a WHERE a.cohort=c.code
               AND a.closed IS NULL AND a.starts<=? AND min(a.ends,a.starts+3600)>?) AS active
        FROM cohorts c LEFT JOIN roster r ON r.group_code=c.code
        GROUP BY c.code ORDER BY c.year,c.track,c.code""",(now,now))]
    result = dict(groups=groups, group=group, now=stamp(now), month=month,
                  subject='', sessions=[], students=[])
    if group is None:
        return result
    allowed_group(db,group)
    result['subject'] = ' · '.join(v[0] for v in db.execute("""
        SELECT s.code||' '||s.title FROM subjects s JOIN cohorts c
        ON c.track=s.track AND c.year=s.year WHERE c.code=? ORDER BY s.code""",(group,)))
    pairs = db.execute("""SELECT * FROM attendance_pairs WHERE cohort=? AND starts>=?
        AND starts<? ORDER BY starts,id""", (group,lo,hi)).fetchall()
    for pair in pairs:
        status, part = phase(pair,now)
        result['sessions'].append(dict(id=pair['id'],start=stamp(pair['starts']),
            mid=stamp(pair['middle']),end=stamp(pair['ends']),topic=pair['topic'],
            cutoff=stamp(cutoff(pair)),notify=stamp(pair['starts']+CLASS_SECONDS),
            closed=stamp(pair['closed']) if pair['closed'] is not None else None,
            state=status,part=part))
    names = dict(db.execute('SELECT id,name FROM roster WHERE group_code=?',(group,)))
    roll = {}
    for row in db.execute("""SELECT a.*,r.name FROM attendance_roll a
        JOIN roster r ON r.id=a.student JOIN attendance_pairs x ON x.id=a.pair
        WHERE x.cohort=? AND x.starts>=? AND x.starts<?""",(group,lo,hi)):
        roll[row['pair'],row['student']] = row
        names[row['student']] = row['name']
    for student in sorted(names, key=lambda x:(names[x].casefold().replace('ё','е'),x)):
        marks = {}
        for pair in pairs:
            row = roll.get((pair['id'],student))
            marks[str(pair['id'])] = [cell(pair,row,i,now) for i in (1,2)]
        result['students'].append(dict(id=student,name=names[student],marks=marks))
    return result


def number(data,key):
    n=data.get(key)
    if type(n) is not int or not 1<=n<=9223372036854775807:
        raise Invalid('Некорректное значение в запросе.')
    return n


def change(db, data, actor, now):
    group = data.get('group')
    allowed_group(db,group)
    month = data.get('month',stamp(now)[:7])
    month_range(month)
    action = data.get('action')
    if action=='start':
        duration = number(data,'minutes')
        if duration*60!=CLASS_SECONDS:
            raise Invalid('Продолжительность пары — 90 минут. Обновите журнал.')
        topic = data.get('topic','')
        if not isinstance(topic,str) or len(topic)>100:
            raise Invalid('Сократите тему до 100 символов.')
        start = data.get('start')
        if start is None:
            start = now
        else:
            if not isinstance(start,str) or not re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}',start):
                raise Invalid('Укажите дату и время по Москве.')
            try:
                start=int(dt.datetime.fromisoformat(start).replace(tzinfo=MSK).timestamp())
            except ValueError:
                raise Invalid('Укажите существующую дату и время.') from None
            if start<now:
                raise Invalid('Это время уже прошло. Откройте пару сейчас или выберите другое время.')
        end=start+duration*60
        if db.execute("""SELECT 1 FROM attendance_pairs WHERE cohort=? AND closed IS NULL
                    AND min(ends,starts+3600)>? AND starts<? LIMIT 1""",(group,start,start+AUTO_SECONDS)).fetchone():
            raise Invalid('В это время у группы уже есть занятие. Выберите другой интервал.', '409 Conflict')
        pair_id=db.execute("""INSERT INTO attendance_pairs(cohort,starts,middle,ends,topic,opened_by,created)
                       VALUES(?,?,?,?,?,?,?)""",(group,start,start+duration*30,end,topic.strip(),actor,now)).lastrowid
        db.execute("""INSERT INTO attendance_roll(pair,student,joined)
                    SELECT ?,id,? FROM roster WHERE group_code=?""",(pair_id,now,group))
        return stamp(start)[:7]
    if action not in ('close','mark'):
        raise Invalid('Неизвестное действие.')
    ident=number(data,'session')
    pair=db.execute('SELECT * FROM attendance_pairs WHERE id=? AND cohort=?',(ident,group)).fetchone()
    if not pair:
        raise Invalid('Занятие не найдено. Обновите журнал.', '409 Conflict')
    if action=='close':
        status,_=phase(pair,now)
        if status=='closed':
            raise Invalid('Это занятие уже закрыто.', '409 Conflict')
        if status=='planned':
            db.execute('DELETE FROM attendance_pairs WHERE id=?',(ident,))
        else:
            db.execute('UPDATE attendance_pairs SET closed=?,closed_by=? WHERE id=?',(now,actor,ident))
        return month
    if now<pair['starts']:
        raise Invalid('Ручные отметки доступны с начала пары.')
    student=number(data,'student')
    half=number(data,'half')
    value=data.get('value')
    if value not in ('present','absent','auto') or half not in (1,2):
        raise Invalid('Проверьте отметку и половину пары.')
    row=db.execute('SELECT * FROM attendance_roll WHERE pair=? AND student=?',(ident,student)).fetchone()
    current=cell(pair,row,half,now)
    if current=='na':
        raise Invalid('Студент не входил в состав группы на этом занятии.')
    if data.get('expected')!=current:
        raise Invalid('Отметка уже изменилась. Обновите журнал и проверьте ячейку.', '409 Conflict')
    db.execute(f'UPDATE attendance_roll SET override{half}=? WHERE pair=? AND student=?',
               (None if value=='auto' else value,ident,student))
    db.execute("""INSERT INTO attendance_edits(pair,student,half,previous,choice,actor,changed)
            VALUES(?,?,?,?,?,?,?)""",(ident,student,half,current,value,actor,now))
    return month

def response(start, data, status='200 OK'):
    return p.response(start,json.dumps(data,ensure_ascii=False),status,
                      content_type='application/json; charset=utf-8')


def local_post(env):
    return (env.get('HTTP_X_ATTENDANCE')=='1'
            and env.get('HTTP_SEC_FETCH_SITE','same-origin')=='same-origin')


def journal(env,start,active,staff):
    import management
    if not active or not staff or staff['disabled'] or staff['role'] not in ROLES:
        return response(start,dict(error='Недостаточно прав.'),'403 Forbidden')
    method=env['REQUEST_METHOD']
    try:
        if method not in ('GET','POST'):
            raise Invalid('Метод не поддерживается.', '405 Method Not Allowed')
        post=method=='POST'
        if post:
            if not local_post(env) or not env.get('attendance.same_origin'):
                raise Invalid('Обновите страницу журнала.', '403 Forbidden')
            size=env.get('CONTENT_LENGTH','')
            if (env.get('CONTENT_TYPE','').split(';')[0].strip().lower()!='application/json'
                    or not re.fullmatch('[0-9]{1,4}',size) or not 1<=int(size)<=2048):
                raise Invalid('Некорректный запрос.')
            try:
                data=json.loads(env['wsgi.input'].read(int(size)).decode('utf-8'))
                json.dumps(data,ensure_ascii=False).encode('utf-8')
            except (ValueError,RecursionError):
                raise Invalid('Некорректный запрос.') from None
            if type(data) is not dict:
                raise Invalid('Некорректный запрос.')
            group=data.get('group')
        else:
            params=parse_qs(env.get('QUERY_STRING',''),keep_blank_values=True)
            group=params.get('group',[None])[0]
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE' if post else 'BEGIN')
            now=int(time.time())
            if post:
                month=change(db,data,active['login'],now)
            else:
                month=params.get('month',[None])[0]
                if month is None:
                    opened=db.execute("""SELECT starts FROM attendance_pairs WHERE cohort=? AND
                        starts<=? AND min(ends,starts+3600)>? AND closed IS NULL""",(group,now,now)).fetchone()
                    month=stamp(opened[0] if opened else now)[:7]
            info=state(db,group,month,now)
        if post and data['action'] in ('start','close'):
            _wake.set()
        if not post and params.get('format')==['xlsx']:
            if not group:
                raise Invalid('Для выгрузки выберите группу.')
            import attendance_xlsx
            title=quote('Посещаемость '+group+' '+month+'.xlsx',safe='')
            name=f"attachment; filename=\"attendance-{month}.xlsx\"; filename*=UTF-8''{title}"
            return p.response(start,attendance_xlsx.workbook(info),
                    content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers=[('Content-Disposition',name)])
        if post or params.get('json')==['1']:
            return response(start,info)
        serial=json.dumps(info,ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
        body=(p.ROOT/'attendance-ui.html').read_text().replace('__ATTENDANCE_DATA__',serial)
        return p.response(start,p.page('Посещаемость',management.navbar()+body))
    except Invalid as exc:
        return response(start,dict(error=str(exc)),exc.status)
    except sqlite3.OperationalError:
        LOG.exception('Attendance journal unavailable')
        return response(start,dict(error='Не удалось обновить журнал. Повторите попытку.'),'503 Service Unavailable')


# Only successful authentication and the dedicated foreground signal can call this.
# No record is written before a session, after closing, or for repeated activity.
def observe(db,account,now):
    match=db.execute("""SELECT x.id,x.starts,x.middle,x.ends,a.seen1,a.seen2
        FROM accounts u JOIN roster r ON r.id=u.roster_id
        JOIN attendance_pairs x ON x.cohort=r.group_code
        JOIN attendance_roll a ON a.pair=x.id AND a.student=r.id
        WHERE u.id=? AND x.starts<=? AND min(x.ends,x.starts+3600)>? AND x.closed IS NULL
          AND NOT EXISTS(SELECT 1 FROM student_access WHERE roster=r.id AND blocked=1)
        ORDER BY x.starts LIMIT 1""",(account,now+15,now)).fetchone()
    if not match:
        return 10
    if now<match['starts']:
        return match['starts']-now
    half=1 if now<match['middle'] else 2
    quiet=min(60,match['starts']+AUTO_SECONDS-now,(match['middle'] if half==1 else match['ends'])-now)
    if match['seen'+str(half)] is not None:
        return quiet
    # Re-check under the write lock so a concurrent close or transfer wins.
    db.execute(f"""UPDATE attendance_roll SET seen{half}=?
        WHERE pair=? AND seen{half} IS NULL AND student=(
            SELECT r.id FROM accounts u JOIN roster r ON r.id=u.roster_id
            JOIN attendance_pairs x ON x.cohort=r.group_code WHERE x.id=?
            AND u.id=? AND x.closed IS NULL AND x.starts<=? AND min(x.ends,x.starts+3600)>?
            AND NOT EXISTS(SELECT 1 FROM student_access WHERE roster=r.id AND blocked=1)
        )""",(now,match['id'],match['id'],account,now,now))
    return quiet


def process_due(db, now):
    """Run inside a write transaction. Commit notices and the report together."""
    assert db.in_transaction
    pair=db.execute("""SELECT x.* FROM attendance_pairs x
        LEFT JOIN attendance_reports r ON r.pair=x.id
        WHERE r.pair IS NULL AND x.starts<=? ORDER BY x.starts,x.id LIMIT 1""",
        (now-CLASS_SECONDS,)).fetchone()
    if not pair:
        return False
    start=dt.datetime.fromtimestamp(pair['starts'],MSK).strftime('%d.%m.%Y в %H:%M')
    total=0
    for row in db.execute("""SELECT a.*,u.id AS account FROM attendance_roll a
            JOIN accounts u ON u.roster_id=a.student WHERE a.pair=?""",(pair['id'],)):
        missing=[n for n in (1,2) if cell(pair,row,n,now) in ('absent','manual-absent')]
        if not missing:
            continue
        part={ (1,):'первую половину занятия',(2,):'вторую половину занятия',
               (1,2):'обе половины занятия' }[tuple(missing)]
        text=(f'Вы пропустили {part}. Группа {pair["cohort"]}, {start} МСК. '
              'Вам выставлена отметка «Отсутствие на занятии» (Н). '
              'Если вы были на паре, обратитесь к преподавателю.')
        db.execute("""INSERT INTO student_notices(account,sender,sender_name,sender_role,title,body,created)
          VALUES(?,'attendance','Система','Система','Вы пропустили занятие',?,?)""",
          (row['account'],text,now))
        total+=1
    db.execute('INSERT INTO attendance_reports(pair,processed,messages) VALUES(?,?,?)',
               (pair['id'],now,total))
    return True


def _report_loop():
    # The next deadline is stored in the database, so restart or a closed browser
    # cannot lose an outstanding notification. An interrupted batch rolls back.
    while True:
        _wake.clear()
        try:
            with p.database() as db:
                first=db.execute("""SELECT min(x.starts) FROM attendance_pairs x
                         LEFT JOIN attendance_reports r ON r.pair=x.id WHERE r.pair IS NULL""").fetchone()[0]
                wait=60 if first is None else first+CLASS_SECONDS-time.time()
                if wait<=0:
                    db.execute('BEGIN IMMEDIATE')
                    process_due(db,int(time.time()))
                    continue
            _wake.wait(min(60,wait))
        except Exception:
            LOG.exception('Could not send attendance notifications')
            _wake.wait(15)


def start_worker():
    thread=threading.Thread(target=_report_loop,daemon=True,name='attendance-reports')
    thread.start()
    return thread


def signed_in(token):
    try:
        now=int(time.time())
        with p.database() as db:
            row=db.execute('SELECT account_id FROM sessions WHERE token_hash=? AND expires>?',
                           (p.digest(token),now)).fetchone()
            if row:
                observe(db,row[0],now)
    except sqlite3.Error:
        # Attendance must never prevent access to the course.
        LOG.exception('Attendance on login failed')


def script(account):
    return (p.ROOT/'attendance-activity.html').read_text().replace('__ATT_ACCOUNT__',str(int(account)))


def student_script(env,account):
    path=env.get('PATH_INFO','')
    if env.get('REQUEST_METHOD')!='GET':
        return ''
    if (path in ('/modules','/my-progress','/profile')
            or re.fullmatch(r'/modules/custom/[a-zA-Z0-9_-]+',path)
            or (path=='/' and env.get('HTTP_HOST')=='disk.kab205.test')):
        return script(account)
    return ''


def pulse(env,start,who):
    if (env['REQUEST_METHOD']!='POST' or not local_post(env)
            or who[0]!='student' or env.get('HTTP_X_ATTENDANCE_ACCOUNT')!=str(who[1])
            or env.get('CONTENT_LENGTH','') not in ('0','')):
        return response(start,dict(error='Недоступно.'),'403 Forbidden')
    try:
        with p.database() as db:
            quiet=observe(db,int(who[1]),int(time.time()))
    except sqlite3.Error:
        LOG.exception('Attendance signal failed')
        return response(start,{},'503 Service Unavailable')
    return response(start,dict(quiet=max(0,quiet-1)))


# Sandboxed lessons cannot send authenticated HTTP requests. Forward only a signal
# to their parent, never the entered text, keys, or the user's identity.
FRAME = """<script>
(()=>{
 if (window.parent===window) return;
 let last=0;
 function signal(){
   const now=Date.now();
   if(document.visibilityState!=='visible'||now-last<250)return;
   last=now;parent.postMessage({type:'op-att-active'},'*');
 }
 for(const evt of ['pointerdown','keydown','touchstart','wheel','input']){
   addEventListener(evt,e=>{if(e.isTrusted)signal()},{capture:true,passive:true});
 }
 document.addEventListener('timeupdate',e=>{
   if(e.target instanceof HTMLVideoElement&&!e.target.paused&&!e.target.ended)signal();
 },true);
})();
</script>"""
