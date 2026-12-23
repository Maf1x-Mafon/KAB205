"""Run only in a disposable copy of the source tree."""
import io, json, os, secrets, time, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sandbox = tempfile.TemporaryDirectory()
sys.path.insert(0,str(root))
from build import build
app = build(Path(sandbox.name) / 'portal')
(app/'roster.txt').touch()
os.environ['KAB205_DB']=str(app/'private'/'portal.sqlite3')
sys.path.insert(0,str(app))
import admin_login as a, portal as p, disk_portal as disk, owner_accounts, os_lab, course_editor
assert p.ROOT == app
import management, academic, prompt_lobby, attendance, community, site_security, admin_domain
for mod in (a,management,academic,prompt_lobby,attendance,disk,community,site_security,admin_domain):
    mod.setup()
token=secrets.token_hex(16)
owner=owner_accounts.OWNER
expires=int(time.time())+600
with p.database() as db:
    db.execute('INSERT INTO admin_sessions VALUES(?,?,?)',(p.digest(token),owner,expires))
    db.execute("INSERT INTO roster(id,group_code,name,search_name) VALUES(1,?,'A B','a b')",(p.GROUPS[0],))
    db.execute("INSERT INTO accounts VALUES(1,1,'a@example.invalid',?,?)",(b'x',b'x'))
    db.execute("INSERT INTO sessions VALUES(?,1,?)",(p.digest(token),expires))
    db.execute("INSERT INTO disk_sessions VALUES(?,'student','1',?)",(p.digest(token),expires))
    if not db.execute('SELECT 1 FROM extra_courses WHERE id=?',(os_lab.SERVER,)).fetchone():
        os_lab.register(db)

def req(path,data=None,code=200,host='admin.kab205.test',cookie=a.COOKIE,**extra):
    raw=json.dumps(data).encode() if data is not None else b''
    url,_,query=path.partition('?')
    env=dict(PATH_INFO=url.encode().decode('latin1'),QUERY_STRING=query,HTTP_HOST=host,
             HTTP_COOKIE=cookie+'='+token,HTTP_ORIGIN='https://'+host,REMOTE_ADDR='127.0.0.1',
             REQUEST_METHOD='POST' if raw else 'GET',CONTENT_TYPE='application/json',CONTENT_LENGTH=str(len(raw)),**extra)
    env['wsgi.input']=io.BytesIO(raw)
    result=[]
    body=b''.join(a.application(env,lambda status,headers:result.extend([status,headers])))
    assert int(result[0][:3])==code,(path,result[0],body[:90])
    return body

main=token
other=secrets.token_hex(16)
with p.database() as db:
 db.execute("INSERT INTO roster(id,group_code,name,search_name) VALUES(2,?,'Beta B','beta b')",(p.GROUPS[0],))
 db.execute("INSERT INTO accounts VALUES(2,2,'b@example.invalid',?,?)",(b'x',b'x'))
 db.execute("INSERT INTO sessions VALUES(?,2,?)",(p.digest(other),expires))
def st(d=None,path='/messenger/social',code=200):
 return json.loads(req(path,d,code,'kab205.test',p.COOKIE))
assert st(dict(op='search',q='be'))['items']
st(dict(op='invite',id=2))
chat='/messenger/api?room=fr:1'
st(None,chat,403)
token=other
st(dict(op='accept',id=1))
st(dict(room='fr:1',nonce='abcdefghijk',body='Привет'),chat)
token=main
assert st(None,chat)['messages'][0]['body']=='Привет'
st(dict(room='fr:1',action='clear',through=1,viewer='student:1',confirm=True),chat)
assert not st(None,chat)['messages']
st(dict(op='ask',body='Можно вопрос?'))
assert json.loads(req('/messenger/social'))['questions']
req('/messenger/social',dict(op='answer',id=1,body='Да'))
req('/messenger/social',dict(op='answer',id=1,body='Да'),409)
assert len(st(None,'/messenger/api?room=sc:1')['messages'])==2
print('PASS')
import quiz_cast,social
with p.database() as db:
 assert 400 in quiz_cast.unlocked(db,1)
 look=quiz_cast.current(db,1)
 look['top']=32
 quiz_cast.save(db,1,look,int(time.time()))
 assert quiz_cast.current(db,1)['top']==32
print('wardrobe PASS')
st(dict(action='open-student',room='fr:1'),chat,403)
st(dict(action='mute',room='fr:1'),chat,403)
st(dict(body='https://example.org',room='fr:1'),chat,400)
if social.gifs():assert req('/messenger/gif/0',host='kab205.test',cookie=p.COOKIE).startswith(b'GIF')
with p.database() as db:
 for uid in [1,2,1]:
  db.execute("INSERT INTO student_notices(account,sender,sender_name,sender_role,title,body,created) VALUES(?,'bot','bot','teacher','title','body',1)",(uid,))
 last=db.execute('SELECT max(id) FROM student_notices').fetchone()[0]
st(dict(confirm=True,through=last),'/communications/clear')
with p.database() as db:
 assert not db.execute('SELECT 1 FROM student_notices WHERE account=1').fetchone()
 assert db.execute('SELECT 1 FROM student_notices WHERE account=2').fetchone()
print('notices PASS')
import backup_runtime as br, backup_domain, backup_notices as notices
import zipfile, hashlib, re
from urllib.parse import urlencode
assert br.folder().is_relative_to(app)
for i in range(4):
 f=br.folder()/f'{i}.zip'
 with zipfile.ZipFile(f,'w') as z:
  z.writestr('private/portal.sqlite3',b'example')
  z.writestr('manifest.json',json.dumps({'version':1,'files':{'private/portal.sqlite3':hashlib.sha256(b'example').hexdigest()}}))
 os.utime(f,(100+i,100+i))
 notices.created(f,'daily')
active={'login':owner}
assert not notices.clear({'login':'nobody'},999)
assert notices.clear(active,999) and not notices.rows(active)
def post(action,**opts):
 raw=urlencode(dict(action=action,**opts)).encode()
 env={'backup.key':'test','backup.owner':active,'HTTP_ORIGIN':backup_domain.BASE,
      'PATH_INFO':'/admin/backups','REQUEST_METHOD':'POST','CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw)}
 return b''.join(br.route(env,lambda *args:None)).decode()
screen=post('prune-prepare')
assert len(list(br.folder().glob('*.zip')))==4
post('prune-confirm',token=re.search('name="token" value="([^"]+)"',screen)[1],
     name='Старые резервные копии',confirmation='ОЧИСТИТЬ',slider='100',accepted='yes')
assert sorted(x.name for x in br.folder().glob('*.zip'))==['2.zip','3.zip']
print('prune PASS')
