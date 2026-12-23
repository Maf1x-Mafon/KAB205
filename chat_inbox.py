"""Per-recipient staff inbox. GET requests never advance a read cursor."""
import time
import chat_history

MUTE_SECONDS = {-1, 0, 3600, 28800, 86400}


def setup(db):
    chat_history.setup(db)
    db.execute("""CREATE TABLE IF NOT EXISTS chat_mutes(
        login TEXT NOT NULL REFERENCES staff_accounts(login) ON DELETE CASCADE,
        room TEXT NOT NULL, until_time INTEGER NOT NULL,
        quiet_channel INTEGER NOT NULL DEFAULT 0, quiet_dm INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(login,room))""")
    db.execute('CREATE INDEX IF NOT EXISTS staff_messages_recipient ON staff_messages(recipient,sender,id)')


def change(db, login, room, peer, data):
    """The caller has authenticated the sender, checked origin and resolved the room."""
    action = data.get('action')
    if action in chat_history.ACTIONS:
        chat_history.change_staff(db,login,peer,data)
    elif action == 'read':
        through = data.get('through')
        if type(through) is not int or not 1 <= through < 2**63:
            raise ValueError()
        if peer:
            valid = db.execute("""SELECT 1 FROM staff_messages WHERE id=? AND
                ((sender=? AND recipient=?) OR (sender=? AND recipient=?))""",
                (through, login, peer, peer, login)).fetchone()
        else:
            valid = db.execute('SELECT 1 FROM channel_messages WHERE room=? AND id=?',
                               (room, through)).fetchone()
        if not valid:
            raise ValueError()
        db.execute("""INSERT INTO channel_reads(login,room,last_id) VALUES(?,?,?)
            ON CONFLICT(login,room) DO UPDATE SET last_id=MAX(last_id,excluded.last_id)""",
            (login, data['room'], through))
    elif action == 'mute':
        seconds = data.get('seconds')
        if type(seconds) is not int or seconds not in MUTE_SECONDS:
            raise ValueError()
        until = int(time.time()) + seconds if seconds > 0 else seconds
        # Do not replay older muted messages, even after unmuting within the same second.
        db.execute("""INSERT INTO chat_mutes(login,room,until_time,quiet_channel,quiet_dm)
            VALUES(?,?,?,(SELECT IFNULL(MAX(id),0) FROM channel_messages),
                   (SELECT IFNULL(MAX(id),0) FROM staff_messages))
            ON CONFLICT(login,room) DO UPDATE SET until_time=excluded.until_time,
            quiet_channel=excluded.quiet_channel,quiet_dm=excluded.quiet_dm""",
            (login, data['room'], until))
    else:
        raise ValueError()


# Only messages addressed to this employee, in their own bot chat or the staff room.
# The receipt:* rooms used for deduplication are never a source of unread items.
_INCOMING = """
    SELECT 'dm:'||m.sender AS key,m.id,m.sender,m.created,1 AS private
      FROM staff_messages m JOIN staff_accounts a ON a.login=m.sender
      LEFT JOIN channel_reads r ON r.login=:login AND r.room='dm:'||m.sender
     WHERE m.recipient=:login AND m.sender!=:login AND a.disabled=0 AND a.role!='external'
       AND m.id>IFNULL(r.last_id,0)
    UNION ALL
    SELECT CASE WHEN m.room='general' THEN 'general' ELSE 'server' END,
           m.id,m.sender,m.created,0
      FROM channel_messages m
      LEFT JOIN channel_reads r ON r.login=:login AND r.room=CASE WHEN m.room='general' THEN 'general' ELSE 'server' END
     WHERE m.room IN ('general','server:'||:login) AND m.sender!=:login
       AND m.id>IFNULL(r.last_id,0)
"""


def counts(db, login):
    from student_dialogues import unread_staff
    return unread_staff(db,login) + db.execute('SELECT COUNT(*) FROM (' + _INCOMING + ')', {'login': login}).fetchone()[0]


def inbox(db, login, people=None):
    if people is None:
        people = db.execute("""SELECT login,name FROM staff_accounts
            WHERE disabled=0 AND role!='external' AND login!=?""", (login,))
    names = {p['login']: p['name'] or p['login'] for p in people}
    names.update({'__system__': 'Система', '__server__': 'Сервер'})
    now = int(time.time())
    prefs = {row['room']: row for row in db.execute('SELECT * FROM chat_mutes WHERE login=?', (login,))}

    def muted_until(key):
        until = prefs[key]['until_time'] if key in prefs else 0
        return until if until == -1 or until > now else 0

    def silent(key, msg):
        pref = prefs.get(key)
        if not pref:
            return False
        return (muted_until(key) or msg['created'] < pref['until_time'] or
                msg['id'] <= pref['quiet_dm' if msg['private'] else 'quiet_channel'])

    rooms = {key: {'latest': 0, 'unread': 0, 'mutedUntil': muted_until(key), 'notice': None}
             for key in ['general', 'server', *('dm:'+user for user in names if not user.startswith('__'))]}
    chat_history.mark_hidden(db,login,rooms)
    args = {'login': login, 'recent': now-25}
    for key, n, latest in db.execute('SELECT key,COUNT(*),MAX(id) FROM (' + _INCOMING + ') GROUP BY key', args):
        if key in rooms:
            rooms[key].update(unread=n, latest=latest)
    # A muted sender in the shared room must not suppress a colleague's other alert.
    # Return only a sender label. No private message text or command output on unrelated screens.
    for msg in db.execute('SELECT * FROM (' + _INCOMING + ') WHERE created>=:recent ORDER BY created DESC,id DESC', args):
        key = msg['key']
        sender = msg['sender']
        source = 'server' if sender in ('__system__','__server__') else 'dm:'+sender
        if key not in rooms or rooms[key]['notice'] or silent(key,msg) or silent(source,msg):
            continue
        rooms[key]['notice'] = {'id': msg['id'], 'sender': sender, 'name': names.get(sender, sender),
                                'created': msg['created']}
    from student_dialogues import conversations
    rooms.update(conversations(db,('staff',login)))
    return {'login': login, 'now': now, 'rooms': rooms, 'total': sum(r['unread'] for r in rooms.values())}
