"""Личные открытки в студенческом кабинете."""
import hashlib,hmac,secrets,time
import portal as p
import seasons

WISHES=(
  'С тобой даже понедельник становится лучше!',
  'Спасибо, что умеешь поддержать. Ценю нашу дружбу!',
  'Мне очень нравится проводить с тобой время.',
  'Улыбнись! Кто-то сегодня думает о тебе.',
  'С тобой я готовлюсь к сессии с удовольствием!',
  'Ты делаешь наш колледж теплее. Спасибо!',
  'Желаю тебе любви, лёгких пар и исполнения желаний!',
  'Пусть сегодня тебя порадует что-нибудь неожиданное!',
)
STYLES=('rose','plum','sun')
def setup():
    with p.database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS valentine_cards(
           year INTEGER NOT NULL,
           sender INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
           recipient INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
           wish INTEGER NOT NULL, design TEXT NOT NULL, created INTEGER NOT NULL,
           PRIMARY KEY(year,sender,recipient),CHECK(sender!=recipient));
        CREATE INDEX IF NOT EXISTS valentine_inbox ON valentine_cards(year,recipient,created);
        CREATE TABLE IF NOT EXISTS valentine_off(
           account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS valentine_config(id INTEGER PRIMARY KEY CHECK(id=1),seed BLOB NOT NULL);
        INSERT OR IGNORE INTO valentine_config VALUES(1,randomblob(32));
        """)

def panel(account):
    if not seasons.love_day(seasons.today()):return ''
    return (p.ROOT/'valentines.html').read_text()

ACTIVE=""" FROM accounts a JOIN roster r ON r.id=a.roster_id
 WHERE NOT EXISTS (SELECT 1 FROM student_access sa WHERE sa.roster=a.roster_id AND sa.blocked=1)"""
OPEN=""" AND NOT EXISTS(SELECT 1 FROM valentine_off off WHERE off.account=a.id)"""
INFO="SELECT a.id,r.group_code,r.name"
def cardname(row):
    return row['name']+' · '+row['group_code']

def mailbox(db,me,year):
    def letters(direction):
        other,side=('sender','recipient') if direction=='in' else ('recipient','sender')
        rows=db.execute('SELECT r.name,r.group_code,v.wish,v.design,v.created FROM valentine_cards v JOIN accounts a ON a.id=v.'+other+' JOIN roster r ON r.id=a.roster_id WHERE v.year=? AND v.'+side+'=? ORDER BY v.created DESC,v.rowid DESC',(year,me))
        return [dict(person=cardname(r),wish=r['wish'],design=r['design'],date=r['created']) for r in rows]
    return dict(received=letters('in'),sent=letters('out'),wishes=WISHES,
        enabled=not bool(db.execute('SELECT 1 FROM valentine_off WHERE account=?',(me,)).fetchone()))

def route(env,start):
    import community
    reply=lambda obj,status='200 OK':community.reply(start,obj,status)
    role=community.identity(env)
    if not role or role[0]!='student':return reply({},'403 Forbidden')
    me=int(role[1])
    method=env.get('REQUEST_METHOD')
    if method not in ('GET','POST'):return reply({},'405 Method Not Allowed')
    if method=='POST' and (not community.allowed_origin(env) or env.get('CONTENT_TYPE','').split(';')[0].strip()!='application/json'):
        return reply({},'403 Forbidden')
    try:
        body=community.data(env,2048) if method=='POST' else {}
        action=body.get('action') if method=='POST' else 'list'
        if method=='POST' and action not in ('search','send','receive'):raise ValueError()
        with p.database() as db:
            if action in ('receive','send'):db.execute('BEGIN IMMEDIATE')
            day=seasons.today()
            if not seasons.love_day(day):return reply({'closed':True},'403 Forbidden')
            author=db.execute(INFO+ACTIVE+' AND a.id=?',(me,)).fetchone()
            if not author:return reply({},'403 Forbidden')
            if action=='receive':
                if type(body.get('enabled'))!=bool:raise ValueError()
                if body['enabled']:db.execute('DELETE FROM valentine_off WHERE account=?',(me,))
                else:db.execute('INSERT OR IGNORE INTO valentine_off(account) VALUES(?)',(me,))
            if action in ('list','receive'):
                return reply(dict(mailbox(db,me,day.year),me=cardname(author)))
            seed=db.execute('SELECT seed FROM valentine_config WHERE id=1').fetchone()[0]
            def token(r):
                s=f"{me}/{day.year}/{r['id']}/{r['group_code']}/{r['name']}"
                return hmac.new(seed,s.encode(),hashlib.sha256).hexdigest()[:32]
            def people():
                return db.execute(INFO+ACTIVE+OPEN+' AND a.id!=? ORDER BY r.name,r.group_code,a.id',(me,))
            if action=='search':
                name=body.get('name')
                if not isinstance(name,str) or not 2<=len(name.strip())<=70:raise ValueError()
                words=p.normalized(name).split()
                if sum(c.isalpha() for c in name)<2:raise ValueError()
                result=[]
                sent={r[0] for r in db.execute('SELECT recipient FROM valentine_cards WHERE year=? AND sender=?',(day.year,me))}
                for r in people():
                    if not all(w in p.normalized(cardname(r)) for w in words):continue
                    result.append(dict(key=token(r),person=cardname(r),sent=r['id'] in sent))
                    if len(result)>=10:break
                return reply({'results':result})
            key=body.get('target')
            wish=body.get('wish')
            style=body.get('design')
            if (not isinstance(key,str) or len(key)!=32 or not key.isascii() or
                type(wish)!=int or not 0<=wish<len(WISHES) or style not in STYLES):raise ValueError()
            target=next((r for r in people() if secrets.compare_digest(key,token(r))),None)
            if not target:return reply({},'404 Not Found')
            now=int(time.time())
            if db.execute('SELECT count(*) FROM valentine_cards WHERE sender=? AND created>?',(me,now-60)).fetchone()[0]>=5:
                return reply({},'429 Too Many Requests')
            sent=db.execute('INSERT OR IGNORE INTO valentine_cards(year,sender,recipient,wish,design,created) VALUES (?,?,?,?,?,?)',
                (day.year,me,target['id'],wish,style,now))
            if not sent.rowcount:return reply({},'409 Conflict')
            db.execute('INSERT INTO student_notices(account,sender,sender_name,sender_role,title,body,created) VALUES (?,?,?,?,?,?,?)',
                (target['id'],'valentine',author['name'],author['group_code'],'Вам валентинка!',WISHES[wish],now))
            return reply({'ok':True})
    except (ValueError,UnicodeError,TypeError,RecursionError):return reply({},'400 Bad Request')

