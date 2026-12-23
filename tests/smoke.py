"""Run only in a disposable copy of the source tree."""
import io, json, os, secrets, time, sys, tempfile, shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sandbox = tempfile.TemporaryDirectory()
app = Path(sandbox.name)
for file in root.iterdir():
    if file.is_file() and file.suffix in {'.py','.css','.html','.js','.json','.txt','.png','.svg'}:
        shutil.copyfile(file,app/file.name)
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

for name in ['Пример Анна Ивановна','Анна Ивановна']:
    req('/account-ui/staff-style',dict(action='name',name=name,login='other'))
    assert owner_accounts.profile(owner)['name']==name
req('/account-ui/staff-style',dict(action='name',name='<script>'),400)
req('/admin/courses/new')
key=json.loads(req('/admin/courses/new',dict(title='Demo',description='Test',subject=1,html='<h1>Test</h1>',visible=False)))['url'].split('?')[0]
assert b'course-source' in req(key+'?view=settings')
with p.database() as db:
    assert db.execute('SELECT visible FROM extra_courses WHERE id=?',(key.split('/')[-1],)).fetchone()[0]==0
for path in [key]+['/admin/courses/'+k for k in os_lab.IDS]:
    url=path+'/editor'
    model=json.loads(req(url))
    model['text']=model['text'].replace('Test','New') if not model['native'] else model['text'].replace('"title": "', '"title": "New ',1)
    assert json.loads(req(url,model))['saved']
    req(url,model,409)
    assert 'New' in json.loads(req(url))['text']
name='Папка 100%/Задание %20 №1.pdf'
file=disk.ROOT/name
file.parent.mkdir()
file.write_bytes(b'012345')
def get(name,code=200,**kw):
    return req('/file/'+name+'?download=1',host=disk.HOST,cookie=disk.COOKIE,code=code,**kw)
assert get(name)==b'012345'
assert get(name,206,HTTP_RANGE='bytes=2-')==b'2345'
get('../secret',403)
url='/admin/courses/python/editor'
model=json.loads(req(url))
rows=json.loads(model['text'])
assert len(rows)==72
rows[0][0]='New <tag>'
model['text']=json.dumps(rows,ensure_ascii=False)
req(url,model)
assert 'New &lt;tag&gt;' in p.MODULE_PATH.read_text()
assert b'staff-identity' in req('/account-ui/profile')
req('/file/'+name,host=disk.HOST,cookie='invalid',code=400)
print('PASS')
