"""Student friendships and a first-responder queue for staff."""
import re
import time
import unicodedata
import chat_history
import owner_accounts
import portal as p

def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS friendships(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        a INTEGER REFERENCES accounts(id) ON DELETE CASCADE,
        b INTEGER REFERENCES accounts(id) ON DELETE CASCADE,
        initiator INTEGER NOT NULL, accepted INTEGER DEFAULT 0,
        a_read INTEGER DEFAULT 0,b_read INTEGER DEFAULT 0,
        a_cut INTEGER DEFAULT 0,b_cut INTEGER DEFAULT 0,
        a_hidden INTEGER DEFAULT 0,b_hidden INTEGER DEFAULT 0,
        UNIQUE(a,b), CHECK(a<b AND initiator IN (a,b)));
    CREATE TABLE IF NOT EXISTS friend_messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, pair INTEGER REFERENCES friendships(id) ON DELETE CASCADE,
        sender INTEGER,body TEXT,created INTEGER,nonce TEXT, UNIQUE(pair,sender,nonce));
    CREATE INDEX IF NOT EXISTS fm_order ON friend_messages(pair,id);
    CREATE TABLE IF NOT EXISTS help_queue(
        id INTEGER PRIMARY KEY AUTOINCREMENT,account INTEGER UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
        body TEXT,created INTEGER);
    """)

def clean(body):
    if not isinstance(body,str) or not 0<len(body.strip())<=4000:raise ValueError
    text=unicodedata.normalize('NFKC',body).casefold().replace('ё','е')
    text=text.translate(str.maketrans('aceopxykmtb036','асеорхукмтвозб'))
    compact=re.sub('[^а-я]','',text)
    compact=re.sub(r'(.)\1+',r'\1',compact)
    if (re.search(r'хуй|ху[еяи]в|пизд|бля[тд]|еба[тнл]|ебу[чт]|мудак|гандон|залуп|шлюх|долбоеб|пидор|пидарас|дроч|порн|сексчат|суицидчеллендж',compact)
        or re.search(r'\b(?:сука|бля|лох|дебил|идиот|тварь|fuck\w*|shit|bitch|porn\w*|nudes?|xxx)\b',body.casefold())
        or re.search('[🖕🔞🍆🍑💦]|[\u202a-\u202e\u2066-\u2069]',body)
        or re.search(r'(?i)(?:https?://|www\.|t\.me/|discord\.gg/)',body)):
        raise ValueError
    return body.strip()

def active(db,uid):
    return db.execute("""SELECT r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id
      WHERE a.id=? AND NOT EXISTS (SELECT 1 FROM student_access WHERE roster=r.id AND blocked=1)""",(uid,)).fetchone()

def rooms(db,uid):
    result={}
    for pair in db.execute('SELECT * FROM friendships WHERE accepted=1 AND ? IN (a,b)',(uid,)):
        side='a' if uid==pair['a'] else 'b'
        peer=pair['b' if side=='a' else 'a']
        person=active(db,peer)
        if not person:continue
        n,last=db.execute('SELECT count(*),max(id) FROM friend_messages WHERE pair=? AND sender=? AND id>?',
            (pair['id'],peer,pair[side+'_read'])).fetchone()
        result['fr:'+str(pair['id'])]=dict(name=' · '.join(person),avatar=peer,unread=n,latest=last or 0,
            mutedUntil=0,notice=dict(id=last,name=person[0]) if last else None,hidden=bool(pair[side+'_hidden']))
    return result

def private(db,who,room,d,env,start):
    from community import reply
    from student_dialogues import _inbox
    from chat_presence import cards
    uid=int(who[1])
    if not re.fullmatch(r'fr:[1-9]\d{0,17}',room):raise ValueError
    key=int(room[3:])
    pair=db.execute('SELECT * FROM friendships WHERE id=? AND accepted=1 AND ? IN (a,b)',(key,uid)).fetchone()
    if not pair or not active(db,pair['a']) or not active(db,pair['b']):
        return reply(start,{'error':'Чат недоступен.'},'403 Forbidden')
    side='a' if uid==pair['a'] else 'b'
    cut=pair[side+'_cut']
    if d is not None:
        action=d.get('action')
        if action in ('clear','delete','reopen'):
            last=db.execute('SELECT coalesce(max(id),0) FROM friend_messages WHERE pair=?',(key,)).fetchone()[0]
            chat_history._check(d,'student:'+str(uid),last,cut)
            if action=='reopen':
                db.execute(f'UPDATE friendships SET {side}_hidden=0 WHERE id=?',(key,))
            else:
                db.execute(f'UPDATE friendships SET {side}_cut=?,{side}_read=?,{side}_hidden=? WHERE id=?',
                    (last,last,int(action=='delete'),key))
        elif action=='read':
            seq=d['through']
            if type(seq)!=int or not 0<seq<2**63 or not db.execute('SELECT 1 FROM friend_messages WHERE pair=? AND id=?',(key,seq)).fetchone():raise ValueError
            db.execute(f'UPDATE friendships SET {side}_read=max({side}_read,?) WHERE id=?',(seq,key))
        elif 'action' not in d:
            nonce=d['nonce']
            if not isinstance(nonce,str) or not 8<=len(nonce)<=80:raise ValueError
            db.execute('INSERT OR IGNORE INTO friend_messages(pair,sender,body,created,nonce) VALUES(?,?,?,?,?)',
                (key,uid,clean(d['body']),int(time.time()),nonce))
            db.execute('UPDATE friendships SET a_hidden=0,b_hidden=0 WHERE id=?',(key,))
        else:raise ValueError
        return reply(start,dict(ok=True,inbox=_inbox(db,who)))
    inbox=_inbox(db,who)
    messages=[dict(row) for row in db.execute("""SELECT m.id,r.name,m.body,m.created,m.sender FROM friend_messages m
        JOIN accounts a ON a.id=m.sender JOIN roster r ON r.id=a.roster_id
        WHERE pair=? AND m.id>? ORDER BY m.id DESC LIMIT 100""",(key,cut))][::-1]
    for m in messages:m['sender']='student:'+str(m['sender'])
    return reply(start,dict(room=room,people=[],messages=messages,login='student:'+str(uid),inbox=inbox,
        cards=cards(db,who,[],inbox,env)))

def route(env,start,who):
    import community,student_dialogues
    from community import reply
    role,user=who
    try:
        d=community.data(env) if env['REQUEST_METHOD']=='POST' else {}
        op=d.get('op','list')
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE' if op not in ('list','search') else 'BEGIN')
            if role=='staff':
                staff=owner_accounts.profile(user,db)
                if not staff or staff['disabled'] or staff['role'] not in ('owner','admin','teacher'):raise ValueError
                if op=='answer':
                    if type(d['id'])!=int:raise ValueError
                    q=db.execute('SELECT * FROM help_queue WHERE id=?',(d['id'],)).fetchone()
                    if not q:return reply(start,dict(error='Уже ответил другой сотрудник.'),'409 Conflict')
                    answer=clean(d['body'])
                    chat=student_dialogues.open_student(db,who,q['account'])
                    cid=int(chat['room'][3:])
                    for sender,body in [('student',q['body']),('staff',answer)]:
                        student_dialogues._change(db,(sender,user),cid,dict(body=body,nonce='question-'+str(q['id'])))
                    db.execute('DELETE FROM help_queue WHERE id=?',(q['id'],))
                    return reply(start,chat)
                if op!='list':raise ValueError
                return reply(start,dict(questions=[dict(q) for q in db.execute("""SELECT q.id,q.body,q.created,r.name,r.group_code
                    FROM help_queue q JOIN accounts a ON a.id=q.account JOIN roster r ON r.id=a.roster_id
                    WHERE NOT EXISTS(SELECT 1 FROM student_access WHERE roster=r.id AND blocked=1) ORDER BY q.id""")]))
            if role!='student' or not active(db,user):raise ValueError
            uid=int(user)
            if op=='ask':
                if not db.execute('INSERT OR IGNORE INTO help_queue(account,body,created) VALUES(?,?,?)',
                                  (uid,clean(d['body']),int(time.time()))).rowcount:raise ValueError
            elif op in ('invite','accept','remove'):
                other=d['id']
                if type(other)!=int or not 0<other<2**63 or other==uid or not active(db,other):raise ValueError
                a,b=sorted((uid,other))
                if op=='invite':
                    if db.execute('SELECT count(*) FROM friendships WHERE initiator=? AND accepted=0',(uid,)).fetchone()[0]>=20:raise ValueError
                    db.execute('INSERT OR IGNORE INTO friendships(a,b,initiator) VALUES(?,?,?)',(a,b,uid))
                if op=='accept':
                    if not db.execute('UPDATE friendships SET accepted=1 WHERE a=? AND b=? AND initiator=? AND accepted=0',(a,b,other)).rowcount:raise ValueError
                    for u in (a,b):db.execute("INSERT OR IGNORE INTO wardrobe_achievements VALUES(?,'friend',?)",(u,int(time.time())))
                if op=='remove':db.execute('DELETE FROM friendships WHERE a=? AND b=?',(a,b))
            elif op not in ('list','search'):raise ValueError
            items=[]
            for row in db.execute('SELECT * FROM friendships WHERE ? IN (a,b) ORDER BY accepted,id DESC',(uid,)):
                other=row['a'] if uid==row['b'] else row['b']
                person=active(db,other)
                if person:items.append(dict(id=other,name=' · '.join(person),room='fr:'+str(row['id']),
                    state='friend' if row['accepted'] else 'out' if row['initiator']==uid else 'in'))
            if op=='search':
                q=p.normalized(d['q'])
                if len(q)<2 or len(q)>80:raise ValueError
                existing={item['id'] for item in items}
                for row in db.execute("""SELECT a.id,r.name,r.group_code FROM accounts a JOIN roster r ON r.id=a.roster_id
                    WHERE instr(r.search_name,?) AND a.id<>? AND NOT EXISTS(SELECT 1 FROM student_access
                    WHERE roster=r.id AND blocked=1) ORDER BY r.name LIMIT 25""",(q,uid)):
                    if row[0] not in existing:items.append(dict(id=row[0],name=row[1]+' · '+row[2],state='new'))
            pending=db.execute('SELECT body FROM help_queue WHERE account=?',(uid,)).fetchone()
            return reply(start,dict(items=items,pending=pending[0] if pending else ''))
    except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
        return reply(start,dict(error='Проверьте действие или текст. Без оскорблений и внешних ссылок.'),'400 Bad Request')

def clear_notices(db,uid,data):
    last=data.get('through')
    if type(last)!=int or not 0<last<2**63 or data.get('confirm') is not True:return False
    db.execute('DELETE FROM student_notices WHERE account=? AND id<=?',(uid,last))
    return True

from functools import lru_cache
@lru_cache(maxsize=1)
def gifs():
    import json
    source=p.ROOT/'reactions.json'
    return json.loads(source.read_text()) if source.exists() else []

def gif(path,start):
    import base64
    match=re.fullmatch('/messenger/gif/([0-9]{1,2})',path)
    if not match or int(match[1])>=len(gifs()):return p.response(start,b'','404 Not Found',content_type='image/gif')
    raw=base64.b64decode(gifs()[int(match[1])])
    start('200 OK',[('Content-Type','image/gif'),('Content-Length',str(len(raw))),('Cache-Control','private,max-age=86400'),('X-Content-Type-Options','nosniff')])
    return [raw]
