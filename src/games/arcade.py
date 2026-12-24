"""Account-bound arcade runs and replayed achievement results."""
import json
import secrets
import time
import portal as p
from arcade_rules import LIMITS,replay

def setup(db):
    db.execute('''CREATE TABLE IF NOT EXISTS arcade_runs(
        account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
        token TEXT NOT NULL,game INTEGER NOT NULL,seed INTEGER NOT NULL,
        created INTEGER NOT NULL,score INTEGER NOT NULL DEFAULT 0)''')

def route(env,start,student):
    from community import reply,allowed_origin,data
    if not student:return reply(start,{'error':'Войдите в аккаунт студента.'},'403 Forbidden')
    if env['REQUEST_METHOD']!='POST':return reply(start,{},'405 Method Not Allowed')
    if not allowed_origin(env):return reply(start,{},'403 Forbidden')
    try:
        d=data(env,180000)
        uid=int(student[0]);now=int(time.time())
        if d.get('action')=='start':
            game=d['game']
            if type(game)!=int or not 0<=game<4:raise ValueError()
            token=secrets.token_urlsafe(24);seed=secrets.randbits(32)
            with p.database() as db:
                db.execute('INSERT INTO arcade_runs VALUES(?,?,?,?,?,0) ON CONFLICT(account) DO UPDATE SET token=excluded.token,game=excluded.game,seed=excluded.seed,created=excluded.created,score=0',(uid,p.digest(token),game,seed,now))
            return reply(start,dict(token=token,seed=seed,levels=LIMITS[game]))
        if d.get('action')!='finish' or not isinstance(d.get('token'),str):raise ValueError()
        with p.database() as db:
            row=db.execute('SELECT * FROM arcade_runs WHERE account=? AND token=? AND created>?',(uid,p.digest(d['token']),now-86400)).fetchone()
        if not row:return reply(start,{'error':'Партия устарела. Начните новую игру.'},'409 Conflict')
        score,duration=replay(row['game'],row['seed'],d['events'])
        if score<row['score'] or duration>max(0,now-row['created']+3)*1000:raise ValueError()
        unlocked=[]
        with p.database() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('UPDATE arcade_runs SET score=max(score,?) WHERE account=? AND token=?',(score,uid,p.digest(d['token']))).rowcount:raise ValueError()
            for i,level in enumerate(LIMITS[row['game']]):
                if score<level:continue
                changed=db.execute('INSERT OR IGNORE INTO wardrobe_achievements VALUES(?,?,?)',(uid,f"arcade:{row['game']}:{i}",now)).rowcount
                if changed:unlocked.append(i+1)
        return reply(start,dict(score=score,unlocked=unlocked))
    except (ValueError,TypeError,KeyError,OverflowError):
        return reply(start,{'error':'Не удалось подтвердить результат партии.'},'400 Bad Request')
