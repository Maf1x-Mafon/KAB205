"""Validated wardrobe settings. No user-supplied markup or image URLs."""
import json
import hashlib
from functools import lru_cache
from pathlib import Path
from quiz_format import Invalid

COUNTS = dict(skin=6, hair=10, color=6, top=75, pants=22, shoes=23, hat=19, glasses=4)
MOTIONS = ('dance','wave','jump','cheer','sway','float','flip','spin','star')


def setup(db):
    db.execute("CREATE TABLE IF NOT EXISTS wardrobe_achievements(account INTEGER,goal TEXT,stamp INTEGER,PRIMARY KEY(account,goal))")
    db.execute("""CREATE TABLE IF NOT EXISTS quiz_characters(
        account INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
        costume TEXT NOT NULL, updated INTEGER NOT NULL)""")
    columns = {row[1] for row in db.execute('PRAGMA table_info(prompt_entries)')}
    if 'confirmed' not in columns:
        db.execute('ALTER TABLE prompt_entries ADD COLUMN confirmed INTEGER NOT NULL DEFAULT 0')
    if 'cast_look' not in columns:
        db.execute('ALTER TABLE prompt_entries ADD COLUMN cast_look TEXT')


def face_details(o):
    return '<path fill="none" stroke="#2b2039" stroke-width="2.1" d="M44 57L39 53M43 60L38 58M84 57L89 53M85 60L90 58"/><g fill="#ffcf56" stroke="#74442b" stroke-width="1.2"><circle cx="28" cy="70" r="3.4"/><circle cx="100" cy="70" r="3.4"/></g>' if o.get('gender')==1 else ''

def checked(look):
    if (not isinstance(look,dict) or look.keys()-{'gender'}!=COUNTS.keys()|{'motion'} or type(look.get('gender',0)) is not int or look.get('gender',0) not in (0,1) or
        look['motion'] not in MOTIONS or
        any(type(look[k]) is not int or not 0 <= look[k] < n for k,n in COUNTS.items())):
        raise Invalid('Выберите одежду и движение из гардероба.')
    return look


def costume(uid, raw=None):
    if raw:
        try:
            return checked(json.loads(raw))
        except (ValueError,TypeError,Invalid):
            pass
    # A consistent initial look for accounts with no saved choices yet.
    seed=hashlib.blake2s(('quiz-cast-v1-'+str(uid)).encode()).digest()
    look={k:seed[i]%(8 if k=="top" else 5 if k in ("pants","shoes") else 8 if k=="hair" else 7 if k=="hat" else n) for i,(k,n) in enumerate(COUNTS.items())}
    if seed[9]%2: look['hat']=0
    if seed[10]%3: look['glasses']=0
    return dict(look,motion=MOTIONS[seed[8]%len(MOTIONS)])


def current(db, uid):
    row=db.execute('SELECT costume FROM quiz_characters WHERE account=?',(uid,)).fetchone()
    return costume(uid, row[0] if row else None)


LEVELS={8: 5, 15: 8, 10: 10, 9: 15, 16: 18, 11: 20, 17: 25, 12: 30}
@lru_cache(maxsize=1)
def game_items():
    return json.loads((Path(__file__).parent/'wardrobe_items.json').read_text())

def game_reward(part,value):
    return next((x['reward'] for x in game_items().get(part,[]) if x['index']==value),None)

def reward_item(part,value):
    item=game_reward(part,value)
    if item:return item
    if part=='top' and 1<=value<=7:return 110+value
    if part=='pants' and 1<=value<=4:return 130+value
    if part=='shoes' and 1<=value<=4:return 140+value
    if part=='hat' and value>0:return 150+value
    if part=='glasses' and value>0:return 160+value
    return None

def unlocked(db,uid):
    n=db.execute("select coalesce((select completed from progress where account_id=?),0)+coalesce((select sum(completed) from extra_work where account=?),0)",(uid,uid)).fetchone()[0]
    goals={r[0] for r in db.execute('select goal from wardrobe_achievements where account=?',(uid,))}
    tree=db.execute("select 1 from sqlite_master where type='table' and name='winter_tree_2027'").fetchone()
    tree=bool(tree and db.execute('select 1 from winter_tree_2027 where account=?',(uid,)).fetchone())
    if tree:
        db.execute("insert or ignore into wardrobe_achievements values(?,?,?)",(uid,'tree',0))
        goals.add('tree')
    tree=tree or 'tree' in goals
    extra={i for i,ok in [(100,tree),(101,'skin' in goals),(102,'save' in goals),(103,n>=1),(104,n>=2),(105,n>=3),(106,n>=5),(107,n>=10)] if ok}
    extra.update(108+i for i,t in enumerate([0,1,2,3,5,8,10,12,15,20,25,30]) if n>=t and (t>0 or "save" in goals))
    import seasons,time
    cfg=db.execute("SELECT mode,students FROM portal_appearance JOIN winter_audience USING(id) WHERE id=1").fetchone()
    active=seasons.current(cfg) if cfg and cfg['students'] else ''
    if active and active==seasons.holiday(seasons.today()):
        goal='festival:'+active
        db.execute("INSERT OR IGNORE INTO wardrobe_achievements VALUES(?,?,?)",(uid,goal,int(time.time())))
        goals.add(goal)
    extra.update(404+i for i,key in enumerate(['winter', 'christmas', 'oldyear', 'water', 'students', 'love', 'defender', 'mar8', 'mas', 'equinox', 'laugh', 'space', 'willow', 'easter', 'may', 'victory', 'letters', 'bell', 'children', 'russia', 'trinity', 'kupala', 'family', 'knowledge', 'teacher', 'halloween', 'unity']) if 'festival:'+key in goals)
    if 'friend' in goals:extra.add(400)
    if db.execute('SELECT 1 FROM prompt_entries WHERE account=? LIMIT 1',(uid,)).fetchone():extra.add(401)
    if n>=7:extra.add(402)
    if n>=16:extra.add(403)
    extra.update(600+i for i in range(12) if 'arcade:'+str(i//3)+':'+str(i%3) in goals)
    old=current(db,uid)
    extra.update(reward_item(k,v) for k,v in old.items() if reward_item(k,v))
    if 'save' in goals:extra.update([111,131,141,151,161])
    if 'skin' in goals:extra.update([112,132,142,152,162])
    if tree:extra.update([113,133,143,153,163])
    if n>=1:extra.update([114,134,144,154])
    if n>=2:extra.add(115);extra.add(155)
    if n>=3:extra.add(116);extra.add(156)
    if n>=5:extra.add(117)
    return sorted(extra|{i for i,t in LEVELS.items() if n>=t}|{r[0] for r in db.execute("select item from campus_award where uid=?",(uid,))})

def save(db, uid, look, now):
    checked(look)
    old=current(db,uid)
    if look.get('skin')!=old.get('skin'):
        db.execute("insert or ignore into wardrobe_achievements values(?,?,?)",(uid,'skin',now))
    db.execute("insert or ignore into wardrobe_achievements values(?,?,?)",(uid,'save',now))
    needed={look[k]+offset for k,offset,limit in [('top',0,8),('pants',5,5),('shoes',10,5)] if limit<=look[k]<{"top":10,"pants":8,"shoes":9}[k]}
    needed.update(reward_item(k,v) for k,v in look.items() if reward_item(k,v))
    if 12<=look['top']<63:needed.add((400+look["top"]-32 if look["top"]>=32 else 100+look["top"]-12))
    if needed and not needed.issubset(unlocked(db,uid)):raise Invalid('Эта награда пока закрыта.')
    value=json.dumps(checked(look),separators=(',',':'))
    db.execute("""INSERT INTO quiz_characters(account,costume,updated) VALUES(?,?,?)
        ON CONFLICT(account) DO UPDATE SET costume=excluded.costume,updated=excluded.updated""",
        (uid,value,now))
    # Capture at join and refresh only for open runs, including after submission.
    db.execute("""UPDATE prompt_entries SET cast_look=? WHERE account=? AND room IN
        (SELECT id FROM prompt_rooms WHERE closed IS NULL AND (ends IS NULL OR ends>?))""",(value,uid,now))


def participants(db, room, uid):
    students=[]
    for account,name,look in db.execute("""SELECT e.account,r.name,e.cast_look
      FROM prompt_entries e JOIN accounts a ON e.account=a.id JOIN roster r ON r.id=a.roster_id
      WHERE e.room=? ORDER BY e.joined,e.rowid""",(room,)):
        parts=name.split()
        label=(parts[1]+' '+parts[0][0]+'.') if len(parts)>1 else name
        students.append(dict(name=label,look=costume(account,look),self=account==uid))
    return students


@lru_cache(maxsize=1)
def portrait_layers():
    return json.loads(Path(__file__).with_name('character_portrait.json').read_text('utf-8'))


def portrait(look, dark):
    hair = look['hair']*6+look['color']
    indexes=({8:0,9:6}.get(look['top'],look['top']),hair,look['skin'],hair,look['glasses'],look['hat'])
    shade='#473648' if dark else '#ffebc9'
    # All six SVG parts come from a static, locally built catalogue.
    shape=''.join(part[i]+(face_details(look) if j==2 else '') for j,(part,i) in enumerate(zip(portrait_layers(),indexes)))
    if look['top']==8:shape=shape.replace('#8960e8','#11cdb0').replace('#5336ae','#075f60')
    if look['top']==9:shape=shape.replace('#30354f','#efac21').replace('#171f34','#965610')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="14 0 100 100"'
            ' stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="14" width="100" height="100" fill="'+shade+'"/>'+shape+'</svg>')
