import base64,hashlib,json,time
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import parse_qs
import staff_style
def cards(db,who,people,inbox,env):
 peers={'self':(who[0],str(who[1]))}
 if who[0]=='staff':
  for row in people:peers['dm:'+row['login']]=('staff',row['login'])
 if who[0]=='student':
  for key,room in inbox['rooms'].items():
   if key.startswith('fr:'):peers[key]=('student',str(room['avatar']))
 import student_dialogues
 for i,login,uid in db.execute('select c.id,c.staff,c.account from student_chats c '+student_dialogues._membership(who),(who[1],)):
  key='sc:'+str(i)
  if key in inbox['rooms']:peers[key]=('student',str(uid)) if who[0]=='staff' else ('staff',login)
 now=int(time.time())
 state={k:(m,t) for k,m,t in db.execute('select person,mode,stamp from campus_presence')}
 looks=dict(db.execute('select login,look from staff_outfits'))
 versions=dict(db.execute('select account,updated from quiz_characters'))
 out={};icons={}
 zone=ZoneInfo('Europe/Moscow')
 for k,(kind,sub) in peers.items():
  mode,t=state.get(kind+':'+sub,('offline',0))
  if mode=='invisible' or not t:mode='offline';label='Не в сети'
  elif now-t>=120:
   mode='offline'
   stamp=datetime.fromtimestamp(t,zone)
   date='сегодня' if stamp.date()==datetime.fromtimestamp(now,zone).date() else stamp.strftime('%d.%m.%Y')
   label='Активность '+date+' в '+stamp.strftime('%H:%M')+' МСК'
  else:label={'online':'В сети','away':'Отошёл','dnd':'Не беспокоить'}.get(mode,'Не в сети')
  card=out[k]=dict(mode=mode,label=label)
  if kind=='student':card.update(uid=int(sub),v=versions.get(int(sub),0))
  else:
   raw=looks.get(sub,'{}')
   card['v']=hashlib.sha256(raw.encode()).hexdigest()[:20]
   icons[card['v']]=raw
 version=hashlib.sha256(str(sorted(icons)).encode()).hexdigest()[:20]
 result=dict(people=out,version=version)
 if parse_qs(env.get('QUERY_STRING','')).get('icons')!=[version]:
  result['icons']={k:'data:image/svg+xml;base64,'+base64.b64encode(staff_style.figure(json.loads(raw) or dict.fromkeys(staff_style.sizes,0),True).encode()).decode() for k,raw in icons.items()}
 return result
