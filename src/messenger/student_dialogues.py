"""Private, staff-initiated, one-to-one conversations. No staff messages or commands here."""
import time
import social
import re
from urllib.parse import parse_qs

import portal as p
import chat_inbox
import chat_history
from communications import public_sender_name


def setup(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS student_chats(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        staff TEXT NOT NULL REFERENCES staff_accounts(login) ON DELETE CASCADE,
        account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
        created INTEGER NOT NULL, student_read INTEGER NOT NULL DEFAULT 0,
        staff_read INTEGER NOT NULL DEFAULT 0, student_until INTEGER NOT NULL DEFAULT 0,
        staff_until INTEGER NOT NULL DEFAULT 0, student_quiet INTEGER NOT NULL DEFAULT 0,
        staff_quiet INTEGER NOT NULL DEFAULT 0, UNIQUE(staff,account)
      );
      CREATE INDEX IF NOT EXISTS chats_by_student ON student_chats(account);
      CREATE TABLE IF NOT EXISTS student_chat_messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, chat INTEGER NOT NULL REFERENCES student_chats(id) ON DELETE CASCADE,
        sender TEXT NOT NULL CHECK(sender IN ('staff','student')),
        body TEXT NOT NULL, created INTEGER NOT NULL, nonce TEXT NOT NULL,
        UNIQUE(chat,sender,nonce)
      );
      CREATE INDEX IF NOT EXISTS chat_conversation ON student_chat_messages(chat,id);
    """)


# Check both sides for every read and write. A blocked student or disabled employee
# cannot be contacted. A reused account ID cannot inherit a deleted account's chats.
_VALID = """
    JOIN staff_accounts s ON s.login=c.staff
    JOIN accounts a ON a.id=c.account JOIN roster r ON r.id=a.roster_id
    WHERE s.disabled=0 AND s.role IN ('owner','admin','teacher')
    AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=r.id AND sa.blocked=1)
"""


def _membership(who):
    if who[0]=='student':return _VALID+' AND c.account=?'
    if who[0]=='staff':return _VALID+' AND c.staff=?'
    raise ValueError()


def _peer(row,staff):
    if staff:return row['student_name']+' · '+row['group_code']
    role='Преподаватель СПО' if row['role']=='teacher' else 'Администратор'
    return public_sender_name(row['staff_name']) or role


def conversations(db,who):
    role,subject=who
    condition=_membership(who)
    # Column names are fixed by the authenticated role. Parameters are never interpolated.
    rows=db.execute(f"""
        SELECT c.id, c.account, h.hidden, h.cutoff, r.name student_name, r.group_code,
          s.name staff_name,s.role,c.{role}_until muted,c.{role}_quiet quiet,
          (SELECT COUNT(*) FROM student_chat_messages m
             WHERE m.chat=c.id AND m.id>c.{role}_read AND m.sender!=?) unread,
          (SELECT MAX(m.id) FROM student_chat_messages m
             WHERE m.chat=c.id AND m.id>c.{role}_read AND m.sender!=?) latest,
          (SELECT MAX(m.id) FROM student_chat_messages m WHERE m.chat=c.id) recent
        FROM student_chats c LEFT JOIN student_chat_history h ON h.chat=c.id AND h.side=?
        {condition} ORDER BY recent DESC,c.id DESC
    """,(role,role,role,subject)).fetchall()
    result={}
    now=int(time.time())
    for row in rows:
        key='sc:'+str(row['id'])
        name=_peer(row,role=='staff')
        until=row['muted']
        muted=until if until==-1 or until>now else 0
        latest=row['latest'] or 0
        notice=None
        if latest>row['quiet'] and not muted:
            when=db.execute('SELECT created FROM student_chat_messages WHERE id=?',(latest,)).fetchone()
            if when and when[0]>=max(until,now-25):
                notice={'name':name,'sender':key,'id':latest,'created':when[0]}
        entry={'name':name,'latest':latest,'unread':row['unread'],'mutedUntil':muted,'notice':notice}
        if row['hidden'] and (row['recent'] or 0)<=row['cutoff']:entry['hidden']=True
        if role=='staff':entry['avatar']=row['account']
        result[key]=entry
    return result


def unread_staff(db,login):
    return db.execute("""SELECT COUNT(*) FROM student_chat_messages m
        JOIN student_chats c ON c.id=m.chat """+_membership(('staff',login))+
        " AND m.sender='student' AND m.id>c.staff_read",(login,)).fetchone()[0]


def _inbox(db,who):
    if who[0]=='staff':
        return chat_inbox.inbox(db,who[1])
    rooms=conversations(db,who)
    rooms.update(social.rooms(db,int(who[1])))
    return {'rooms':rooms,'login':'student:'+str(who[1]),'now':int(time.time()),
            'total':sum(x['unread'] for x in rooms.values())}


def contacts(env,start,who):
    from community import reply
    with p.database() as db:
        if who[0]!='staff' or env['REQUEST_METHOD']!='GET' or not db.execute(
          "SELECT 1 FROM staff_accounts WHERE login=? AND role IN ('teacher','admin','owner') AND disabled=0",
          (who[1],)).fetchone():
            return reply(start,{'error':'Доступ закрыт.'},'403 Forbidden')
        rows=[dict(row) for row in db.execute("""
            SELECT a.id, r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id
            WHERE NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=r.id AND sa.blocked=1)
            ORDER BY r.group_code,r.name,a.id""")]
        return reply(start,{'students':rows})


def open_student(db,who,account):
    if who[0]!='staff' or type(account) is not int or not 0<account<2**63:
        raise ValueError()
    db.execute("""INSERT INTO student_chats(staff,account,created)
        SELECT s.login,a.id,? FROM staff_accounts s JOIN accounts a ON a.id=?
        WHERE s.login=? AND s.disabled=0 AND s.role IN ('teacher','admin','owner')
        AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=a.roster_id AND sa.blocked=1)
        ON CONFLICT(staff,account) DO NOTHING""",(int(time.time()),account,who[1]))
    row=db.execute('SELECT c.id FROM student_chats c '+_membership(who)+' AND c.account=?',(who[1],account)).fetchone()
    if not row:raise ValueError()
    db.execute("UPDATE student_chat_history SET hidden=0 WHERE chat=? AND side='staff'",(row['id'],))
    return {'ok':True,'room':'sc:'+str(row['id'])}


def _chat(db,who,room):
    if not isinstance(room,str) or not re.fullmatch(r'sc:[1-9][0-9]{0,17}',room):raise ValueError()
    return db.execute("""SELECT c.id,c.account,r.name student_name,s.name staff_name,s.role
        FROM student_chats c """+_membership(who)+' AND c.id=?',(who[1],int(room[3:]))).fetchone()


def _messages(db,row,staff):
    if not row:return []
    items=[dict(m) for m in db.execute("""SELECT id,sender,body,created FROM
        (SELECT id,sender,body,created FROM student_chat_messages WHERE chat=? AND
            id>COALESCE((SELECT cutoff FROM student_chat_history WHERE chat=? AND side=?),0)
            ORDER BY id DESC LIMIT 100)
        ORDER BY id""",(row['id'],row['id'],'staff' if staff else 'student'))]
    for msg in items:
        if msg['sender']=='student':
            msg['name']=row['student_name']
            msg['avatar']=row['account']
        else:
            msg['name']=(row['staff_name'] if staff else public_sender_name(row['staff_name'])) or 'Сотрудник'
    return items


def _change(db,who,chat,d):
    role=who[0]
    action=d.get('action')
    if action in chat_history.ACTIONS:
        chat_history.change_private(db,who,chat,d)
    elif action=='read':
        through=d.get('through')
        if type(through) is not int or not 0<through<2**63 or not db.execute(
            'SELECT 1 FROM student_chat_messages WHERE chat=? AND id=?',(chat,through)).fetchone():
            raise ValueError()
        db.execute(f'UPDATE student_chats SET {role}_read=max({role}_read,?) WHERE id=?',(through,chat))
    elif action=='mute':
        seconds=d.get('seconds')
        if type(seconds) is not int or seconds not in chat_inbox.MUTE_SECONDS:raise ValueError()
        until=int(time.time())+seconds if seconds>0 else seconds
        db.execute(f"""UPDATE student_chats SET {role}_until=?,{role}_quiet=
           (SELECT coalesce(max(id),0) FROM student_chat_messages WHERE chat=?) WHERE id=?""",(until,chat,chat))
    elif 'action' not in d:
        body,nonce=d.get('body'),d.get('nonce')
        if not (isinstance(body,str) and body.strip() and len(body)<=4000 and
                isinstance(nonce,str) and 8<=len(nonce)<=80):
            raise ValueError()
        body.encode('utf-8')
        nonce.encode('utf-8')
        db.execute("""INSERT INTO student_chat_messages(chat,sender,body,created,nonce) VALUES(?,?,?,?,?)
          ON CONFLICT(chat,sender,nonce) DO NOTHING""",(chat,role,body.strip(),int(time.time()),nonce))
    else:raise ValueError()


def api(env,start,who,d=None):
    from community import reply
    params=parse_qs(env.get('QUERY_STRING',''))
    staff=who[0]=='staff'
    room=d.get('room') if d is not None else params.get('room',[''])[0]
    if d is not None and 'action' not in d:
        try:social.clean(d.get('body'))
        except ValueError:return reply(start,{'error':'Проверьте текст. Оскорбления и внешние ссылки запрещены.'},'400 Bad Request')
    with p.database() as db:
        db.execute('BEGIN IMMEDIATE' if d is not None else 'BEGIN')
        if d is not None and d.get('action')=='open-student' and staff:
            return reply(start,open_student(db,who,d.get('account')))
        if d is None and params.get('inbox')==['1']:
            return reply(start,{'inbox':_inbox(db,who)})
        if not staff:
            if d is not None and 'action' in d and d['action'] not in ('clear','delete','reopen','read'):
                return reply(start,{'error':'Действие недоступно.'},'403 Forbidden')
            if isinstance(room,str) and room.startswith('fr:'):
                return social.private(db,who,room,d,env,start)
        denied={'error':'Этот чат недоступен.'}
        if not isinstance(room,str) or (room or d is not None) and not room.startswith('sc:'):
            return reply(start,denied,'403 Forbidden')
        chat=_chat(db,who,room) if room else None
        if room and not chat:return reply(start,denied,'403 Forbidden')
        if d is not None:
            _change(db,who,chat['id'],d)
            return reply(start,{'ok':True,'inbox':_inbox(db,who)})
        people=[] if not staff else [dict(r) for r in db.execute(
            "SELECT login,name,role FROM staff_accounts WHERE disabled=0 AND role!='external' AND login<>? ORDER BY name",(who[1],))]
        from chat_presence import cards
        inbox=_inbox(db,who)
        return reply(start,{'login':who[0],'people':people,'messages':_messages(db,chat,staff),
                            'room':room,'inbox':inbox,'cards':cards(db,who,people,inbox,env)})
