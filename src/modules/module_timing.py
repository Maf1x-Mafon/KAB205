"""Wall time for a student's current module attempt, measured by the server.
One start per account and module, shared by every curriculum. The finish is
the timestamp of the accepted final save, not the last view or an admin visit.
"""
from datetime import datetime
import logging
from html import escape
import sqlite3
from zoneinfo import ZoneInfo
from urllib.parse import urlencode

_MSK = ZoneInfo("Europe/Moscow")


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS module_starts(
        account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        course TEXT NOT NULL, revision INTEGER NOT NULL,
        started INTEGER NOT NULL, previous INTEGER NOT NULL,
        PRIMARY KEY(course,account))""")
    # Retain historical first openings only where activity confirms the attempt.
    # A reset invalidates the original start, even if an old pace row survives.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pace_baseline'").fetchone():
        return
    db.execute("""INSERT OR IGNORE INTO module_starts(account,course,revision,started,previous)
        SELECT b.account,b.course,0,b.started,0
        FROM pace_baseline b JOIN accounts a ON a.id=b.account
        LEFT JOIN work_revision rev ON rev.course=b.course AND rev.account=b.account
        LEFT JOIN progress p ON b.course='python' AND p.account_id=b.account
        LEFT JOIN student_work w ON b.course='python' AND w.account_id=b.account
        LEFT JOIN extra_work x ON x.account=b.account AND x.course=b.course
        WHERE b.completed=0 AND coalesce(rev.revision,0)=0
          AND b.started>0 AND b.started<=coalesce(x.updated,p.updated,w.updated)
          AND EXISTS (SELECT 1 FROM lesson_visits l WHERE l.account=b.account
                      AND l.course=b.course AND l.lesson=0 AND l.started=b.started)""")


def opened(db,account,course):
    """Call only on authorized student views. Multiple tabs share a clock."""
    try:
        # Keep the revision and the start in one SQL statement. Partial resets
        # and already-started courses do not count as complete measurements.
        db.execute("""INSERT INTO module_starts(account,course,revision,started,previous)
            SELECT a.id, :course, coalesce(v.revision,0), unixepoch(),
                   coalesce(p.completed,w.completed,0)
            FROM accounts a
            LEFT JOIN work_revision v ON v.account=a.id AND v.course=:course
            LEFT JOIN progress p ON p.account_id=a.id AND :course='python'
            LEFT JOIN extra_work w ON w.account=a.id AND w.course=:course
            WHERE a.id=:account
            ON CONFLICT(course,account) DO UPDATE SET revision=excluded.revision,
              started=excluded.started, previous=excluded.previous
              WHERE module_starts.revision<>excluded.revision""",
            {'account':account,'course':course})
    except sqlite3.OperationalError:
        logging.exception("Could not record module start")


def read(db,course):
    return {account:(started,previous) for account,started,previous in db.execute("""
        SELECT s.account,s.started,s.previous FROM module_starts s
        LEFT JOIN work_revision r ON r.account=s.account AND r.course=s.course
        WHERE s.course=? AND s.revision=coalesce(r.revision,0)""",(course,))}


def completed_group(db,group,python_total):
    """Reuse the same clock in group summaries, only for complete attempts."""
    rows=db.execute("""SELECT s.account,s.course,
        CASE WHEN s.course='python' THEN p.updated ELSE x.updated END - s.started AS elapsed
        FROM module_starts s JOIN accounts a ON a.id=s.account JOIN roster r ON r.id=a.roster_id
        LEFT JOIN work_revision v ON v.account=s.account AND v.course=s.course
        LEFT JOIN progress p ON s.course='python' AND p.account_id=s.account
        LEFT JOIN extra_work x ON x.account=s.account AND x.course=s.course
        LEFT JOIN extra_courses c ON c.id=s.course
        WHERE r.group_code=? AND s.previous=0 AND s.revision=coalesce(v.revision,0)
          AND (p.completed>=? OR (c.lessons>0 AND x.completed>=c.lessons))""",(group,python_total))
    return {(uid,course):duration(elapsed) for uid,course,elapsed in rows if elapsed is not None and elapsed>=0}


def stamp(ts):
    return datetime.fromtimestamp(ts,_MSK).strftime('%d.%m.%Y %H:%M:%S') if ts else ''


def duration(seconds):
    if seconds is None:return 'Нет данных'
    if seconds==0:return 'менее секунды'
    minutes,sec=divmod(seconds,60)
    hours,minute=divmod(minutes,60)
    return ' '.join(f'{v} {unit}' for v,unit in [(hours,'ч'),(minute,'мин'),(sec,'с')] if v)


def interval(starts,row,total):
    start,previous=starts.get(row['id'],(None,0))
    finished=total>0 and row['completed']>=total
    end=row['updated']
    if start and end and end<start:
        # An admin reset can leave the prior save time on the progress record.
        end=None
    seconds=end-start if start and end else None
    return start,end,seconds,finished,previous


def cell(starts,row,total):
    start,end,seconds,done,previous=interval(starts,row,total)
    if not start and not end:
        return '<span class="time-none">Нет данных</span>'
    status='Завершён' if done else 'До сохранения'
    if not end:status='Модуль открыт'
    if previous:status+=f' · с урока {previous+1}'
    first=stamp(start) or 'Нет данных о начале'
    last='Завершение' if done else 'Последнее сохранение'
    detail=f'<span>Начало · {first}</span>'
    if end:detail+=f'<span>{last} · {stamp(end)}</span>'
    return (f'<details class="module-time"><summary><strong>{duration(seconds) if end else "В процессе"}</strong>'
            f'<small>{status}</small></summary>{detail}</details>')


def overview(starts,rows,total):
    times=[]
    for row in rows:
        _,_,seconds,done,previous=interval(starts,row,total)
        if done and not previous and seconds is not None:times.append(seconds)
    summary=(f'<span>Среднее время <strong>{duration(round(sum(times)/len(times)))}</strong></span>'
             f'<span>Минимальное <strong>{duration(min(times))}</strong></span>'
             f'<span>Полных замеров <strong>{len(times)}</strong></span>') if times else '<strong>Время прохождения</strong>'
    return STYLE+f'''<section class="time-overview">{summary}
    <p>От первого открытия до сдачи модуля, с учётом перерывов. У незавершённых работ — до последнего сохранения. Нажмите на время, чтобы увидеть даты по Москве.</p>
    </section>'''


EXPORT_COLUMNS=['Начало (МСК)','Завершение (МСК)','Время в модуле (сек.)','Период замера']


def export_values(starts,row,total):
    start,end,seconds,done,previous=interval(starts,row,total)
    label='До завершения' if done else 'До сохранения'
    if previous:label+=f' с урока {previous+1}'
    return [stamp(start),stamp(end) if done else '',seconds if seconds is not None else '',
            label if seconds is not None else 'Нет данных']


def links(group,search):
    query=escape(urlencode({'group':group,'q':search}),quote=True)
    return (f'<p class="time-exports"><a class="button secondary" href="?{query}&amp;format=csv">Скачать CSV</a>'
            f'<a class="button" href="?{query}&amp;format=xlsx">Скачать Excel</a></p>')


def export(start,rows,starts,course,fmt):
    import csv,io,class_exports,portal
    buf=io.StringIO(newline='')
    writer=csv.writer(buf,delimiter=';')
    def safe(s):
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
    writer.writerow(['Модуль','Студент','Группа','Завершено уроков','Всего уроков','Последнее сохранение (МСК)',*EXPORT_COLUMNS])
    for row in rows:
        writer.writerow([safe(course['title']),safe(row['name']),safe(row['group_code']),row['completed'],
                         course['lessons'],stamp(row['updated']),*export_values(starts,row,course['lessons'])])
    if fmt=='xlsx':return class_exports.excel(start,buf.getvalue(),'kab205-progress')
    return portal.response(start,buf.getvalue().encode('utf-8-sig'),content_type='text/csv; charset=utf-8',
                           headers=[('Content-Disposition','attachment; filename="kab205-progress.csv"')])


STYLE="""<style>
.time-overview{display:flex;flex-wrap:wrap;gap:8px 26px;align-items:baseline;margin:20px 0;padding:16px 18px;border:1px solid #aa874c66;border-radius:14px;background:#cf952209}
.time-overview>span{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}
.time-overview p{flex:1 0 100%;min-width:0;line-height:1.55;font-size:14px;margin:0;opacity:.86}
.time-overview strong{font-variant-numeric:tabular-nums}
.time-exports{display:flex;gap:8px;flex-wrap:wrap}
.module-time{margin:0!important;padding:0!important;background:none!important;border:none!important;min-width:142px}
.module-time summary{cursor:pointer;min-height:44px;padding:2px 0!important;line-height:1.45;display:list-item!important;list-style:revert!important}
.module-time summary::marker{color:#cd9127}
html[data-theme=dark] body.staff-portal main.analytics .module-time summary,
html[data-theme=dark] body.staff-portal main.analytics .module-time summary strong{color:#ffca66!important}
html[data-theme=dark] body.staff-portal main.analytics .module-time summary small{color:#e2ded6!important}
html[data-theme=light] body.staff-portal main.analytics .module-time summary{color:#42351f!important}
.module-time summary:hover strong{text-decoration:underline;text-underline-offset:3px}
.module-time summary strong{font-variant-numeric:tabular-nums;font-weight:650;white-space:normal}
.module-time small,.module-time span,.time-none{display:block;font-size:14px;line-height:1.5;font-weight:400;opacity:.85}
.module-time span{margin-top:5px;font-variant-numeric:tabular-nums;white-space:normal}
@media(max-width:767px){.time-overview{padding:14px}.time-overview>span{width:100%;justify-content:space-between}.module-time{min-width:0}.time-exports>a{flex:1 1 124px;text-align:center;padding-inline:8px!important}}
</style>"""
