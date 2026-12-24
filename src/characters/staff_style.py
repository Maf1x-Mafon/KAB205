import base64,io,json,re,html
from functools import lru_cache
from PIL import Image
import portal as p,quiz_cast,owner_accounts
extras=dict(gender=2,pants=7,shoes=7,hat=7,move=11)
sizes=dict(suit=8,skin=6,hair=10,color=6,glasses=4,stamp=2)
names=['Чёрный смокинг · Красный галстук','Белый смокинг · Бабочка','Классика · Графит','Классика · Бежевый','Колледж · Светлый','Колледж · Тёмный','Жакет · Пудра','Жакет · Ежевика']
def setup(db):
 db.execute("CREATE TABLE IF NOT EXISTS staff_outfits(login TEXT PRIMARY KEY REFERENCES administrators(login) ON DELETE CASCADE,look TEXT NOT NULL)")
def get(login):
 with p.database() as db:
  row=db.execute('select look from staff_outfits where login=?',(login,)).fetchone()
 return json.loads(row[0]) if row else {k:0 for k in sizes}
def valid(o):
 return isinstance(o,dict) and sizes.keys()<=o.keys()<=sizes.keys()|extras.keys() and all(type(o.get(k,0))==int and 0<=o.get(k,0)<n for k,n in extras.items()) and all(type(o[k])==int and 0<=o[k]<n for k,n in sizes.items())
@lru_cache(1)
def badge():
 im=Image.open(p.ROOT/'college.png').convert('RGBA')
 im.thumbnail((96,96))
 b=io.BytesIO();im.save(b,'PNG')
 return '<rect x="72" y="90" rx="1.6" width="11" height="12" fill="#fff"/><image x="72" y="90" width="11" height="12" href="data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()+'"/>'
def figure(o,small=False):
 n=o['suit'];bad=o['stamp']==1
 coat,lapel=[('#171921','#393b46'),('#fffcf6','#202334'),('#444c59','#677181'),('#cba67d','#e4c6a8'),('#dadfe9','#fcfdff'),('#17294b','#304e78'),('#eaa7ad','#fff3e4'),('#723955','#edaac2')][n]
 a=quiz_cast.portrait_layers();h=o['hair']*6+o['color']
 face=a[2][o['skin']]
 if bad:face=face.replace('M41 50Q46 47 51 49','M40 48Q46 51 52 52').replace('M58 70Q64 76 70 70','M57 74Q64 66 71 74')
 else:face=face.replace('M58 70Q64 76 70 70','M56 69Q64 82 72 69Z').replace('M56 69Q64 82 72 69Z" fill="none','M56 69Q64 82 72 69Z" fill="#c94a62')
 head=a[1][h]+face+quiz_cast.face_details(o)+a[3][h]+a[4][o['glasses']]+a[5][o.get('hat',0)]
 skin=['#ffcea4','#ffe3c9','#efb67e','#ce855a','#a65d43','#754036'][o['skin']]
 neck=['<path d="M61 87H67L66 91L68 100L64 105L60 100L62 91Z" fill="#ed343b"/>','<path d="M56 87L64 90L72 87V95L64 92L56 95Z" fill="#171822"/><circle cx="64" cy="91" r="2" fill="#505267"/>'][n] if n<2 else '<path d="M58 86L64 92L70 86" fill="'+skin+'" stroke="#bfc6cc"/>'
 body=f"""<g stroke="#262338" stroke-width="2"><path fill="{coat}" d="M45 84Q32 86 27 109L38 113L47 98H82L93 113L102 106Q96 85 82 84Z"/><circle fill="{skin}" cx="32" cy="113" r="6"/><path fill="{coat}" d="M43 85H85L87 120H41Z"/></g>
 <path fill="#fff" d="M53 84H75L64 109Z"/><path fill="{lapel}" stroke="#151629" stroke-width=".6" d="M54 83L46 90L52 93L49 96L64 110Z M74 83L82 90L76 93L79 96L64 110Z"/>
 {neck}<circle cx="64" cy="113" r="1.5" fill="#dfa450"/>{badge() if n>=4 else ''}"""
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="11 3 106 106" style="width:100%;height:100%" stroke-linecap="round"><rect width="128" height="128" fill="#f2dbb8"/>'+body+head+'</svg>'
def api(env,start,who):
 import community
 try:
  if who[0]!='staff':raise ValueError
  d=community.data(env)
  if d.get('action')=='name':
   save_identity(who[1],d.get('name'))
   return community.reply(start,dict(saved=True))
  o=d['look']
  if not valid(o):raise ValueError
  with p.database() as db:
   a=owner_accounts.profile(who[1],db)
   if not a or a['disabled'] or a['role'] not in ('admin','teacher','owner'):raise ValueError
   if d.get('save') is True:db.execute('insert or replace into staff_outfits values(?,?)',(who[1],json.dumps(o)))
  return community.reply(start,dict(svg=figure(o)))
 except (ValueError,KeyError,TypeError):return community.reply(start,{},'400 Bad Request')

def editor(info):
 import campus
 o=get(info['login'])
 moves=['excellent','dismiss','dance','wave','jump','cheer','sway','float','flip','spin','star']
 look={k:o.get(k,0) for k in ['skin','hair','color','glasses','hat','shoes','pants']}
 look.update(gender=o.get('gender',0),top=o['suit'],motion=moves[o.get('move',o['stamp'])])
 config='window.staffKit='+json.dumps(dict(names=names,moves=moves,badge=badge()),ensure_ascii=False)+';'+(p.ROOT/'staff-kit.js').read_text()
 return '<main class="catalog profile-page"><h1>Личный кабинет</h1>'+identity_form(info['name'])+campus.wardrobe(look,[],config)+'</main>'

def save_identity(login, name):
    if not isinstance(name, str):
        raise ValueError
    parts = name.split()
    if len(parts) not in (2, 3) or len(' '.join(parts)) > 160:
        raise ValueError
    if any(not part[0].isalpha() or any(not c.isalpha() and c not in "-'’." for c in part) for part in parts):
        raise ValueError
    with p.database() as db:
        updated = db.execute("""UPDATE staff_accounts SET name=?
            WHERE login=? AND disabled=0 AND role IN ('owner','admin','teacher')""",
            (' '.join(parts), login))
        if updated.rowcount != 1:
            raise ValueError

def identity_form(name):
    return """<style>
#staff-identity.profile-card{display:flex!important;flex-direction:column;align-items:stretch;gap:14px;width:100%%;max-width:none;box-sizing:border-box}
#staff-identity :is(h2,label,input,button,p){margin:0;text-align:left;min-width:0}
#staff-identity label{display:grid;gap:7px}
#staff-identity input{width:100%%;box-sizing:border-box}
#staff-identity .name-actions{display:flex;justify-content:flex-end;gap:10px;flex-wrap:wrap}
#staff-identity .name-actions button{min-height:44px;text-align:center;white-space:normal}
#staff-identity #short-name{background:transparent!important;color:inherit!important;border:1px solid var(--border,#9876);box-shadow:none}
#staff-identity [role=status]:empty{display:none}
@media(max-width:600px){#staff-identity .name-actions button{width:100%%}}
</style><form class="profile-card" id="staff-identity">
    <h2>Имя на сайте</h2>
    <label>Фамилия, имя и отчество или только имя и отчество
    <input name="display" required autocomplete="name" maxlength="160" value="%s"></label>
    <div class="name-actions">
    <button type="button" class="secondary" id="short-name">Оставить имя и отчество</button>
    <button>Сохранить имя</button></div><p role="status"></p></form>
    <script>(()=>{const f=document.getElementById('staff-identity'),i=f.elements.display,
    status=f.querySelector('[role=status]'),short=f.querySelector('#short-name');
    short.onclick=()=>{const words=i.value.trim().split(/\\s+/);
      if(words.length===3)i.value=words.slice(1).join(' ');
      i.focus()};
    f.onsubmit=async event=>{event.preventDefault();
      try{const r=await fetch('/account-ui/staff-style',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({action:'name',name:i.value})});
        if(!r.ok){status.textContent='Укажите два или три слова. Проверьте имя и права доступа.';return}
        location.reload()
      }catch{status.textContent='Не удалось сохранить имя. Проверьте подключение.'}}})();</script>""" % html.escape(name,quote=True)
