from social_test import *
import os_plan as o,os_shell,practice_tips,academic,admin_settings
D,S=o.PLANS[o.DESKTOP],o.PLANS[o.SERVER]
assert len(S)==13 and len(D)==11
for key in ('title','task','body','quiz'):
 def values(rows):return {v for r in rows for v in (r[key] if key=='body' else [r[key][0] if key=='quiz' else r[key]]) if v}
 assert not values(S)&values(D),key
for row in S[:11:2]:
 lines=['powershell']+[c for c,_ in row['commands']]
 assert all(os_shell.run(row,lines)['steps'])
 assert not all(os_shell.run(row,lines[:-1])['steps'])
 assert len(practice_tips.lesson_hints(row,False))==len(lines)-1
w={'answers':{'0':0},'completed':1}
assert os_lab.for_work(S,w)[0]['quiz']==o.LEGACY_SERVER[0]['quiz']
w['answers']['1']=2
assert os_lab.for_work(S,w)[1]==S[1]
print('PLAN PASS')
with p.database() as db:
 db.execute('UPDATE extra_courses SET visible=1 WHERE id=?',(o.SERVER,))
 db.execute("UPDATE cohorts SET year=2 WHERE code='25ИС2-2'")
 db.execute("update roster set group_code=? where id=1",('25ИС2-2',))
 for key in (academic.LINUX,o.DESKTOP):
  n=db.execute('select lessons from extra_courses where id=?',(key,)).fetchone()[0]
  db.execute('insert or replace into extra_work values(?,1,?,?,?)',(key,json.dumps(dict(completed=n)),n,1))
 rev=admin_settings.revision(db,1,o.SERVER)
path='/modules/custom/'+o.SERVER
page=req(path,host=p.ORIGIN.split('//')[1].split(':')[0],cookie=p.COOKIE)
assert S[0]['title'].encode('unicode_escape') in page
for line in [None,'powershell']+[c for c,_ in S[0]['commands']]:
 result=st(dict(uid=1,rev=rev,i=0,action='command' if line else 'view',line=line),path+'/lab')
assert all(result['sim']['steps']),result
print('STUDENT PASS')
