"""Per-participant visibility. Message bodies, receipts and other participants are never edited."""

ACTIONS = ('clear', 'delete', 'reopen')


class Changed(Exception):
    """New messages arrived while the participant was confirming the action."""


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS staff_chat_history(
        login TEXT NOT NULL REFERENCES staff_accounts(login) ON DELETE CASCADE,
        room TEXT NOT NULL, peer TEXT REFERENCES staff_accounts(login) ON DELETE CASCADE,
        cutoff INTEGER NOT NULL, hidden INTEGER NOT NULL,
        PRIMARY KEY(login,room))""")
    db.execute("""CREATE TABLE IF NOT EXISTS student_chat_history(
        chat INTEGER NOT NULL REFERENCES student_chats(id) ON DELETE CASCADE,
        side TEXT NOT NULL CHECK(side IN ('staff','student')),
        cutoff INTEGER NOT NULL, hidden INTEGER NOT NULL,
        PRIMARY KEY(chat,side))""")


def _staff_source(login, room, peer):
    if peer:
        return ('staff_messages WHERE ((sender=? AND recipient=?) OR (sender=? AND recipient=?))',
                (login,peer,peer,login))
    if room not in ('general','server'):
        raise ValueError()
    return 'channel_messages WHERE room=?', ('server:'+login if room=='server' else room,)


def staff_messages(db, login, room, peer=None):
    source, args = _staff_source(login, room, peer)
    return [dict(row) for row in db.execute(f"""SELECT * FROM (
        SELECT id,sender,body,created FROM {source}
        AND id>COALESCE((SELECT cutoff FROM staff_chat_history WHERE login=? AND room=?),0)
        ORDER BY id DESC LIMIT 100) ORDER BY id""", (*args,login,room))]


def mark_hidden(db, login, rooms):
    # Include outgoing activity too, e.g. a message sent from another client.
    for room,peer,cutoff in db.execute(
            'SELECT room,peer,cutoff FROM staff_chat_history WHERE login=? AND hidden=1',(login,)):
        if room in rooms:
            source, args = _staff_source(login,room,peer)
            if not db.execute(f'SELECT 1 FROM {source} AND id>? LIMIT 1',(*args,cutoff)).fetchone():
                rooms[room]['hidden'] = True


def _check(data, viewer, head, old):
    if data.get('viewer') != viewer or data.get('confirm') is not True:
        raise ValueError()
    through = data.get('through')
    if type(through) is not int or not 0 <= through < 2**63:
        raise ValueError()
    if data['action'] == 'reopen':
        return
    if through != (head if head > old else 0):
        raise Changed()


def change_staff(db, login, peer, data):
    """Caller validates room_access and holds a write transaction."""
    room = data['room']
    source, args = _staff_source(login,room,peer)
    head = db.execute(f'SELECT COALESCE(MAX(id),0) FROM {source}',args).fetchone()[0]
    row = db.execute('SELECT cutoff FROM staff_chat_history WHERE login=? AND room=?',(login,room)).fetchone()
    old = row[0] if row else 0
    _check(data,login,head,old)
    if data['action'] == 'reopen':
        db.execute('UPDATE staff_chat_history SET hidden=0 WHERE login=? AND room=?',(login,room))
        return
    db.execute("""INSERT INTO staff_chat_history(login,room,peer,cutoff,hidden) VALUES(?,?,?,?,?)
        ON CONFLICT(login,room) DO UPDATE SET cutoff=excluded.cutoff,hidden=excluded.hidden""",
        (login,room,peer,max(old,head),data['action']=='delete'))
    db.execute("""INSERT INTO channel_reads(login,room,last_id) VALUES(?,?,?)
        ON CONFLICT(login,room) DO UPDATE SET last_id=MAX(last_id,excluded.last_id)""",
        (login,room,head))
    if room == 'server':
        # Discard only this person's unfinished bot conversation, just like /cancel.
        db.execute('DELETE FROM server_dialogues WHERE login=?',(login,))


def change_private(db, who, chat, data):
    """Caller has checked both participants via student_dialogues._chat."""
    side, subject = who
    if side not in ('student','staff'):
        raise ValueError()
    viewer = 'student:'+str(subject) if side=='student' else subject
    head = db.execute('SELECT COALESCE(MAX(id),0) FROM student_chat_messages WHERE chat=?',(chat,)).fetchone()[0]
    row = db.execute('SELECT cutoff FROM student_chat_history WHERE chat=? AND side=?',(chat,side)).fetchone()
    old = row[0] if row else 0
    _check(data,viewer,head,old)
    if data['action'] == 'reopen':
        db.execute('UPDATE student_chat_history SET hidden=0 WHERE chat=? AND side=?',(chat,side))
        return
    db.execute("""INSERT INTO student_chat_history(chat,side,cutoff,hidden) VALUES(?,?,?,?)
        ON CONFLICT(chat,side) DO UPDATE SET cutoff=excluded.cutoff,hidden=excluded.hidden""",
        (chat,side,max(old,head),data['action']=='delete'))
    db.execute(f'UPDATE student_chats SET {side}_read=max({side}_read,?) WHERE id=?',(head,chat))
