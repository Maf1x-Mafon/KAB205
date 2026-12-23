import time,json
import portal as p,quiz_cast as qc
from quiz_format import Invalid
def setup(db):
 db.executescript("""CREATE TABLE IF NOT EXISTS campus_presence(person TEXT PRIMARY KEY,mode TEXT DEFAULT 'online',stamp INTEGER);
 CREATE TABLE IF NOT EXISTS campus_award(uid INTEGER REFERENCES accounts(id) ON DELETE CASCADE,item INTEGER,staff TEXT,stamp INTEGER,PRIMARY KEY(uid,item));""")
def api(env,start,who):
 from community import reply,data
 import lesson_grants
 try:
  d=data(env)
  key=who[0]+':'+str(who[1])
  now=int(time.time())
  with p.database() as db:
   import owner_accounts
   profile=owner_accounts.profile(who[1],db) if who[0]=='staff' else None
   teacher=bool(profile and not profile['disabled'] and profile['role']=='teacher')
   if d.get('award'):
    if who[0]!='staff' or not lesson_grants.may_edit({'login':who[1]},db):raise ValueError
    uid=int(d['award'])
    if type(d.get('item')) is not int or (d['item'] not in qc.LEVELS and not (teacher and d['item']==18)) or not db.execute('select 1 from accounts where id=?',(uid,)).fetchone():raise ValueError
    db.execute('insert or ignore into campus_award values(?,?,?,?)',(uid,d['item'],who[1],now))
    return reply(start,dict(ok=True))
   if 'look' in d:
    if who[0]!='student':raise ValueError
    qc.save(db,int(who[1]),d['look'],now)
   db.execute("insert into campus_presence(person,stamp) values(?,?) on conflict(person) do update set stamp=excluded.stamp where stamp<?",(key,now,now-35))
   if d.get('mode') in ('online','away','dnd','invisible'):
    db.execute('update campus_presence set mode=? where person=?',(d['mode'],key))
   mode=db.execute('select mode from campus_presence where person=?',(key,)).fetchone()[0]
   others={}
   if who[0]=='staff':
    others={k.split(':',1)[1]:m for k,m in db.execute("select person,mode from campus_presence where person like 'student:%' and stamp>? and mode!='invisible'",(now-120,))}
   return reply(start,dict(teacher=teacher,mode=mode,others=others,ok=True))
 except (Invalid,ValueError,TypeError,KeyError,OverflowError):return reply(start,dict(error='Проверьте выбор и доступ к награде.'),'400 Bad Request')
def editor(avatar,uid):
 with p.database() as db:
  look=qc.current(db,int(uid))
  unlocked=qc.unlocked(db,int(uid))
 return wardrobe(look,unlocked)
def wardrobe(look,unlocked,staff=False):
 read=lambda n:(p.ROOT/n).read_text()
 engine=';\n'.join(read(n+'.js') for n in ('three-160','body3d','head3d','quiz3d'))
 css=''.join(read(n+'.css') for n in ('prompt_lobby','character_art','closet'))
 return f"""<section class="profile-card" id="pq" data-inline-closet>
<style>{css}
#pq[data-inline-closet]{{min-width:0;grid-column:1/-1;width:100%!important;max-width:none!important;box-sizing:border-box;margin-inline:0!important}}
#pq[data-inline-closet] #qd-closet{{position:static;width:100%;max-height:none;border:0;box-shadow:none;background:transparent;display:block;--qd-pad:10px}}
#pq #qd-closet .qd-body{{overscroll-behavior:auto}}
#pq #qd-closet .qd-x{{display:none!important}}
#pq #qd-closet .qd-footer button{{width:auto!important}}
#pq #qd-closet .qd-footer{{flex-wrap:wrap}}
#pq #qd-closet .qd-head{{justify-content:center}}
#pq #qd-closet .qd-turn-hint{{text-align:center}}
#pq .reward-note{{font-size:14px;line-height:1.5;color:var(--q-note)}}
</style>
<script>{staff or ''};{read('character_art.js')};{read('closet.js')};
window.unlocks={json.dumps(unlocked)};
QuizCloset.open({json.dumps(look)},async look=>{{await (window.staffSave||window.campus)({{look}});location.reload()}});
</script><script>{engine}</script>
<p class="reward-note" style="display:{'none' if staff else 'block'}">Сохраняйте персонажа, меняйте внешность, украшайте ёлку и проходите уроки. Условия получения указаны на закрытых вещах.</p></section>"""
