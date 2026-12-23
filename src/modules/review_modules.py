"""Access controls in the authenticated teacher's view of a student's work."""
import json
import time
from html import escape

import lesson_grants
import portal


def _personal_state(db,active,course):
    import management
    if not lesson_grants.may_edit(active,db):
        raise PermissionError
    if course=='python':
        total=management.total()
    else:
        row=db.execute('SELECT lessons FROM extra_courses WHERE id=?',(course,)).fetchone()
        if not row or row[0]<1:
            raise ValueError
        total=row[0]
    marked=[r[0] for r in db.execute(
        'SELECT lesson FROM staff_lesson_marks WHERE login=? AND course=? AND lesson<? ORDER BY lesson',
        (active['login'],course,total))]
    return dict(total=total,marked=marked)


def mark_personal(db,active,data):
    """Personal checkmarks are independent of student access and submissions."""
    if not active or active['login']!=data.get('login'):
        raise PermissionError
    course=data.get('course')
    state=_personal_state(db,active,course)
    i=int(data.get('lesson',-1))
    if not 0<=i<state['total'] or data.get('marked') not in ('0','1'):
        raise ValueError
    if data['marked']=='1':
        db.execute('INSERT OR IGNORE INTO staff_lesson_marks(login,course,lesson,marked) VALUES(?,?,?,?)',
                   (active['login'],course,i,int(time.time())))
        state['marked']=sorted(set(state['marked'])|{i})
    else:
        db.execute('DELETE FROM staff_lesson_marks WHERE login=? AND course=? AND lesson=?',
                   (active['login'],course,i))
        state['marked']=[n for n in state['marked'] if n!=i]
    return state


def personal(active,course):
    import os_plan
    with portal.database() as db:
        try:state=_personal_state(db,active,course)
        except (PermissionError,ValueError):return ''
    state.update(course=course,login=active['login'])
    # The sandbox never receives a staff login or an authenticated write path.
    markup=(portal.ROOT/'staff-checks.html').read_text(encoding='utf-8')
    if course=='python' or course in os_plan.IDS:
        markup+=(portal.ROOT/'review-locks.html').read_text(encoding='utf-8')
    return markup.replace('__STAFF_CHECKS__',json.dumps(state).replace('<','\\u003c'))


def _credit_status(db, roster, account, course, completed, total):
    import admin_settings, finish_step, os_plan
    rev=admin_settings.revision(db,account,course)
    if course=='python':
        row=db.execute('SELECT payload FROM student_work WHERE account_id=?',(account,)).fetchone()
        default={'answers':{},'drafts':{},'solutions':{}}
    else:
        row=db.execute('SELECT payload FROM extra_work WHERE account=? AND course=?',(account,course)).fetchone()
        default={'controls':[]}
    work=json.loads(row[0]) if row else default
    pending=bool(finish_step.ready(work,account,course,total,rev))
    reason=''
    if db.execute('SELECT 1 FROM student_access WHERE roster=? AND blocked=1',(roster,)).fetchone():
        reason='Сначала восстановите доступ студента к кабинету.'
    elif course==os_plan.EXAM and not pending and completed<total:
        if work.get('locked'):
            reason='Сначала восстановите доступ к тестированию.'
        elif not work.get('start'):
            reason='Студент ещё не начал тестирование.'
        elif int(time.time())>=work['start']+5400:
            reason='Время тестирования истекло.'
    return work,dict(revision=rev,pending=pending,creditBlocked=reason)


def credit(db,active,row,data):
    """Grant one contiguous lesson under the caller's BEGIN IMMEDIATE lock."""
    import finish_step
    account=row['account']
    if not account or not lesson_grants.may_edit(active,db):
        raise PermissionError
    if (data.get('confirm')!='yes' or str(account)!=data.get('account')
            or row['group_code']!=data.get('expected_group') or 'cohort' in data):
        raise ValueError
    course=data.get('course')
    options=lesson_grants.published(db,account)
    if course not in options:
        raise PermissionError
    total=options[course][1]
    if course=='python':
        result=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
    else:
        result=db.execute('SELECT completed FROM extra_work WHERE account=? AND course=?',(account,course)).fetchone()
    done=result[0] if result else 0
    if not 0<=done<total or data.get('lesson')!=str(done):
        raise ValueError
    policy=lesson_grants.state(db,account,course)
    if policy.get('restricted') or not lesson_grants.available(policy,done,done):
        raise PermissionError
    work,status=_credit_status(db,row['id'],account,course,done,total)
    if status['creditBlocked'] or status['pending'] or data.get('revision')!=str(status['revision']):
        raise ValueError
    now=int(time.time())
    rev=status['revision']+1
    # Invalidate stale student tabs. Do not manufacture answers, code, time
    # measurements or student submission events for a staff decision.
    db.execute('INSERT INTO work_revision VALUES(?,?,?) ON CONFLICT(account,course) DO UPDATE SET revision=excluded.revision',
               (account,course,rev))
    work.update(account_id=account,completed=done+1,__revision=rev)
    pending=done+1==total
    if pending:
        # Retain the student's separate, untimed confirmation on the last lesson.
        finish_step.stage(db,lambda *args:None,account,course,total,rev,work,now)
    else:
        finish_step.store(db,account,course,work,now)
        if course=='python':
            db.execute('INSERT INTO progress VALUES(?,?,?) ON CONFLICT(account_id) DO UPDATE SET completed=excluded.completed,updated=excluded.updated',
                       (account,done+1,now))
    event=dict(account=account,course=course,lesson=done+1,revision=rev,pending=pending)
    db.execute('INSERT INTO command_audit(actor,action,target,created) VALUES(?,?,?,?)',
               (active['login'],'lesson_credit',json.dumps(event),now))
    return event


def control(active, account, course):
    if not account:
        return ''
    with portal.database() as db:
        if not lesson_grants.may_edit(active,db):
            return ''
        row=db.execute('SELECT roster_id FROM accounts WHERE id=?',(account,)).fetchone()
    if not row or not row[0]:
        return ''
    markup=(portal.ROOT/'review-modules.html').read_text(encoding='utf-8')
    import os_plan
    if course=='python' or course in os_plan.IDS:
        markup+=(portal.ROOT/'review-locks.html').read_text(encoding='utf-8')
    return (markup.replace('__ROSTER__',str(int(row[0])))
                  .replace('__ACCOUNT__',str(int(account)))
                  .replace('__COURSE__',escape(course,quote=True)))


def overview(start, active, roster, account, current=''):
    """Use live progress, even when a teacher has opened a historical snapshot."""
    def reply(value, status='200 OK'):
        return portal.response(start,json.dumps(value),status,content_type='application/json',
                               headers=[('Cache-Control','private, no-store')])
    with portal.database() as db:
        db.execute('BEGIN')
        if not lesson_grants.may_edit(active,db):
            return reply({},'403 Forbidden')
        row=db.execute('''SELECT r.name,r.group_code FROM accounts a
                          JOIN roster r ON a.roster_id=r.id WHERE r.id=? AND a.id=?''',
                       (roster,account)).fetchone()
        if not row:
            return reply({},'409 Conflict')
        done=dict(db.execute('SELECT course,completed FROM extra_work WHERE account=?',(account,)))
        result=db.execute('SELECT completed FROM progress WHERE account_id=?',(account,)).fetchone()
        done['python']=result[0] if result else 0
        items=[]
        for key,(title,size) in lesson_grants.published(db,account).items():
            policy=lesson_grants.state(db,account,key)
            completed=done.get(key,0)
            restricted=bool(policy.get('restricted'))
            strict=restricted and policy.get('strict')
            available=[] if strict else [i for i in range(size) if lesson_grants.available(policy,i,completed)]
            personal=policy['studentOpen']
            group=policy['cohortOpen']
            items.append(dict(key=key,title=title,total=size,completed=completed,
                              available=available,personal=personal,group=group,
                              restricted=restricted,strict=bool(strict),lastAllowed=policy['lessons'].get(size-1,False)))
        selected=next((item for item in items if item['key']==current),None)
        if selected:
            selected['titles']=lesson_grants.names(current)
            _,status=_credit_status(db,roster,account,current,selected['completed'],selected['total'])
            selected.update(status)
        return reply(dict(name=row[0],group=row[1],items=items))

