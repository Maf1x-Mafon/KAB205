"""Lightweight student module documents with lazy, access-checked media."""
import base64,hashlib,hmac,os,re,secrets,time,threading
from pathlib import Path
from functools import lru_cache
from urllib.parse import parse_qs

MIMES={'image/png':'.png','image/jpeg':'.jpg','image/gif':'.gif','image/webp':'.webp','image/svg+xml':'.svg','application/pdf':'.pdf'}
TYPES={v:k for k,v in MIMES.items()}
DATA=re.compile(r'(?P<attr>\b(?:src|href)\s*=\s*)(?P<quote>["\x27])data:(?P<mime>image/(?:png|jpeg|gif|webp|svg\+xml)|application/pdf);base64,(?P<data>[A-Za-z0-9+/=\r\n]+)(?P=quote)',re.I)
DATA_BYTES=re.compile(DATA.pattern.encode(),re.I)
TOKEN_MARKER='__KAB205_MEDIA_TICKET__'
_CACHE_LOCK=threading.RLock()

def _text(path,mtime,size):
 return Path(path).read_text()

def source_text(path):
 path=Path(path);s=path.stat()
 with _CACHE_LOCK:return _text(str(path.resolve()),s.st_mtime_ns,s.st_size)

@lru_cache(maxsize=6)
def _prepare(path,mtime,size):
 import portal as p
 folder=p.ROOT/'private/module-media';folder.mkdir(mode=0o700,parents=True,exist_ok=True)
 names=set()
 def replace(match):
  binary=base64.b64decode(match['data']);mime=match['mime'].decode().lower()
  name=hashlib.sha256(binary).hexdigest()+MIMES[mime];names.add(name)
  target=folder/name
  if not target.exists():
   temp=folder/(name+'.'+secrets.token_hex(4)+'.tmp');temp.write_bytes(binary);temp.replace(target)
  return match['attr']+match['quote']+b'/module-media/'+name.encode()+b'?ticket='+TOKEN_MARKER.encode()+match['quote']
 raw=Path(path).read_bytes()
 if Path(path)==p.MODULE_PATH:
  # The trusted Python examples ship the same wheel as the runtime. Only
  # request it in the worker's existing "import seaborn" branch. If either
  # asset changes independently, the original self-contained branch remains.
  name='seaborn-0.13.2-py3-none-any.whl'
  wheel=p.ROOT/'private/python-runtime'/name
  manifest=wheel.parent/'course-packages.json'
  if wheel.is_file() and manifest.is_file() and name in manifest.read_text():
   embedded=b"Uint8Array.from(atob('"+base64.b64encode(wheel.read_bytes())+b"'),c=>c.charCodeAt(0))"
   on_demand=b"new Uint8Array(await fetch(BASE+'"+name.encode()+b"').then(r=>{if(!r.ok)throw Error('Seaborn '+r.status);return r.arrayBuffer()}))"
   raw=raw.replace(embedded,on_demand,1)
 source=DATA_BYTES.sub(replace,raw).decode()
 def lazy(match):
  tag=match[0]
  if not re.search(r'\bloading\s*=',tag,re.I):tag=tag[:-1]+' loading="lazy">'
  if not re.search(r'\bdecoding\s*=',tag,re.I):tag=tag[:-1]+' decoding="async">'
  return tag
 source=re.sub(r'<img\b[^>]*>',lazy,source,flags=re.I)
 return source,frozenset(names)

def prepared(path):
 path=Path(path);s=path.stat()
 with _CACHE_LOCK:return _prepare(str(path.resolve()),s.st_mtime_ns,s.st_size)

@lru_cache(maxsize=2)
def _secret_cached(root):
 path=Path(root)/'private/module-media.key'
 if not path.exists():
  try:
   fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
   with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
  except FileExistsError:pass
 return path.read_bytes()

def _secret(root):
 with _CACHE_LOCK:return _secret_cached(root)

def document(path,course,account):
 import portal as p
 source,names=prepared(path)
 expiry=int(time.time())//3600*3600+12*3600
 payload=str(account)+'.'+course+'.'+str(expiry)
 signature=hmac.new(_secret(str(p.ROOT)),payload.encode(),hashlib.sha256).hexdigest()
 return source.replace(TOKEN_MARKER,payload+'.'+signature)

@lru_cache(maxsize=6)
def _count(path,mtime,size):
 return len(re.findall(r'<section\b[^>]*class="lesson-page"',_text(path,mtime,size)))
def lesson_count(path):
 path=Path(path);s=path.stat()
 with _CACHE_LOCK:return _count(str(path.resolve()),s.st_mtime_ns,s.st_size)

def staff_document(path,course,login):
 import portal as p
 source,_=prepared(path)
 who='s-'+base64.urlsafe_b64encode(login.encode()).decode().rstrip('=')
 payload=who+'.'+course+'.'+str(int(time.time())//3600*3600+28800)
 signature=hmac.new(_secret(str(p.ROOT)),payload.encode(),hashlib.sha256).hexdigest()
 return source.replace(TOKEN_MARKER,payload+'.'+signature)

def serve(env,start):
 import portal as p,management as m,courses
 def deny():return p.response(start,'Медиа недоступно','403 Forbidden')
 if env.get('REQUEST_METHOD') not in ('GET','HEAD'):return p.response(start,'','405 Method Not Allowed')
 name=env.get('PATH_INFO','').removeprefix('/module-media/')
 if not re.fullmatch(r'[a-f0-9]{64}\.(?:png|jpg|gif|webp|svg|pdf)',name):return deny()
 token=parse_qs(env.get('QUERY_STRING','')).get('ticket',[''])[0]
 parts=token.split('.')
 if len(parts)!=4:return deny()
 account,course,expiry,sig=parts
 staff_login=None
 if account.startswith('s-'):
  try:staff_login=base64.urlsafe_b64decode(account[2:]+'='*(-len(account[2:])%4)).decode()
  except (ValueError,UnicodeError):return deny()
 elif not account.isdecimal():return deny()
 if not expiry.isdecimal() or len(expiry)>12 or int(expiry)<time.time():return deny()
 if not re.fullmatch('python|[a-f0-9]{16}',course):return deny()
 payload='.'.join(parts[:3]);expected=hmac.new(_secret(str(p.ROOT)),payload.encode(),hashlib.sha256).hexdigest()
 if not hmac.compare_digest(sig,expected):return deny()
 if staff_login:
  import owner_accounts
  with p.database() as db:
   staff=owner_accounts.profile(staff_login,db)
   live=db.execute('SELECT 1 FROM administrators a JOIN admin_sessions s ON s.login=a.login WHERE a.login=? AND a.verifier IS NOT NULL AND s.expires>?',(staff_login,time.time())).fetchone()
   if not live or staff and staff['disabled']:return deny()
   if staff and staff['role']=='external':
    visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone() if course=='python' else db.execute('SELECT visible FROM extra_courses WHERE id=?',(course,)).fetchone()
    if not visible or not visible[0]:return deny()
 else:
  with p.database() as db:
   row=db.execute('SELECT a.id FROM accounts a WHERE a.id=? AND NOT EXISTS(SELECT 1 FROM student_access sa WHERE sa.roster=a.roster_id AND sa.blocked=1)',(int(account),)).fetchone()
   if not row:return deny()
   if course=='python':
    visible=db.execute('SELECT visible FROM module_settings WHERE id=1').fetchone()
   else:visible=db.execute('SELECT visible FROM extra_courses WHERE id=?',(course,)).fetchone()
   if not visible or not visible[0]:return deny()
  if courses.prerequisite(int(account),course):return deny()
 source=p.MODULE_PATH if course=='python' else courses.source_path(course)
 _,names=prepared(source)
 if name not in names:return deny()
 path=p.ROOT/'private/module-media'/name
 if not path.is_file():return deny()
 binary=path.read_bytes()
 headers=[('Cache-Control','private, max-age=3600'),('Content-Security-Policy',"default-src 'none'; sandbox"),('Cross-Origin-Resource-Policy','cross-origin')]
 if env.get('REQUEST_METHOD')=='HEAD':
  headers.append(('Content-Length',str(len(binary))))
  return p.response(start,b'',content_type=TYPES[path.suffix],headers=headers)
 return p.response(start,binary,content_type=TYPES[path.suffix],headers=headers)
