import ui_art
"""Consistent snapshots and owner-only recovery, with independent undo metadata."""
import fcntl,datetime as dt,hashlib,html,json,os,re,secrets,sqlite3,sys,tempfile,threading,time,zipfile
from contextlib import contextmanager
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import parse_qs,quote
LOCK=threading.Condition();ACTIVE=0;MAINTENANCE=False;OP=threading.RLock()
RETENTION=24*3600;UNDO_WINDOW=6*3600
CONTROL_FILES={'backup_runtime.py','backup_notices.py','backup_domain.py'}

def folder():
 import portal as p
 root=p.ROOT/'private/backups';root.mkdir(mode=0o700,parents=True,exist_ok=True);return root

@contextmanager
def file_lock():
 with (folder()/'.operation.lock').open('a') as handle:
  fcntl.flock(handle,fcntl.LOCK_EX)
  try:yield
  finally:fcntl.flock(handle,fcntl.LOCK_UN)

@contextmanager
def control():
 with sqlite3.connect(folder()/'.recovery.sqlite3',timeout=15) as db:
  db.row_factory=sqlite3.Row
  db.executescript('''CREATE TABLE IF NOT EXISTS challenges(token TEXT PRIMARY KEY,action TEXT,name TEXT,session TEXT,expires INTEGER);
  CREATE TABLE IF NOT EXISTS recovery(id INTEGER PRIMARY KEY,target TEXT,before_name TEXT,created INTEGER,expires INTEGER,status TEXT);''')
  yield db

def collect(root):
 paths=[x for x in root.iterdir() if x.is_file() and not x.is_symlink() and x.suffix in ('.py','.html','.css','.js','.png','.svg','.json','.ico','.jpg','.jpeg','.webp','.woff','.woff2')]
 for name in ('courses','card-covers','python-runtime','winter-27'):
  base=root/'private'/name
  if base.exists():paths.extend(x for x in base.rglob('*') if x.is_file() and not x.is_symlink())
 paths.extend((root/'private').glob('*.key'))
 key=root/'private/test-key.sha256'
 if key.exists():paths.append(key)
 return paths

def undo_state():
 with control() as db:return db.execute("SELECT * FROM recovery WHERE status='available' AND expires>? ORDER BY id DESC LIMIT 1",(int(time.time()),)).fetchone()

def _valid_archive(path):
 try:
  with zipfile.ZipFile(path) as archive:
   meta=json.loads(archive.read('manifest.json'))
   files=meta['files']
   if meta.get('version')!=1 or 'private/portal.sqlite3' not in files:return False
   return all(hashlib.sha256(archive.read(name)).hexdigest()==digest for name,digest in files.items())
 except (OSError,ValueError,KeyError,zipfile.BadZipFile):
  return False

def prune_candidates(paths,now,protected):
 paths=sorted((path for path in paths if not path.is_symlink() and path.is_file()),key=lambda path:path.stat().st_mtime,reverse=True)
 valid=[]
 for path in paths:
  if _valid_archive(path):valid.append(path)
  if len(valid)==2:break
 if len(valid)<2:return []
 keep=set(valid)
 return [path for path in paths if path not in keep and path.name not in protected]


def _prune():
 state=undo_state();protected={state['before_name']} if state else set();removed=0
 for path in prune_candidates(folder().glob('*.zip'),time.time(),protected):
  path.unlink();removed+=1
 with control() as db:
  db.execute('DELETE FROM challenges WHERE expires<?',(int(time.time()),))
  db.execute("UPDATE recovery SET status='expired' WHERE status='available' AND expires<=?",(int(time.time()),))
  db.execute("DELETE FROM recovery WHERE expires<?",(int(time.time())-30*86400,))
 return removed

def prune():
 with OP,file_lock():return _prune()

def create(label='manual'):
 import portal as p,backup_notices
 if label not in ('daily','manual','before-restore','before-undo'):raise ValueError('Некорректный тип копии')
 with OP,file_lock():
  backup_notices.setup()
  dest=folder();stamp=dt.datetime.now(ZoneInfo('Europe/Moscow')).strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(4)
  name=stamp+'-'+label+'.zip';temp=dest/(name+'.tmp')
  try:
   with tempfile.TemporaryDirectory(dir=dest) as work:
    snapshot=Path(work)/'portal.sqlite3'
    with sqlite3.connect(p.DB_PATH) as source,sqlite3.connect(snapshot) as target:source.backup(target)
    with sqlite3.connect(snapshot) as db:
     if db.execute('pragma integrity_check').fetchone()[0]!='ok':raise ValueError('Ошибка проверки базы')
     counts={t:db.execute('select count(*) from '+t).fetchone()[0] for t in ('roster','accounts','student_work','progress','extra_work')}
    manifest={'version':1,'created':dt.datetime.now(ZoneInfo('Europe/Moscow')).isoformat(),'counts':counts,'files':{}}
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
     for source in collect(p.ROOT)+[snapshot]:
      rel='private/portal.sqlite3' if source==snapshot else source.relative_to(p.ROOT).as_posix()
      data=source.read_bytes();manifest['files'][rel]=hashlib.sha256(data).hexdigest();z.writestr(rel,data)
     z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False))
    temp.chmod(0o600);temp.replace(dest/name)
   backup_notices.created(dest/name,label)
   return name
  finally:temp.unlink(missing_ok=True)

def checked(name):
 if not re.fullmatch(r'[0-9]{8}-[0-9]{6}-[a-f0-9]+-(?:daily|manual|before-restore|before-undo)\.zip',name):raise ValueError('Некорректное имя копии')
 path=folder()/name
 if path.is_symlink() or not path.is_file():raise ValueError('Копия не найдена')
 return path

def _apply_unlocked(name):
 import portal as p
 path=checked(name)
 with zipfile.ZipFile(path) as z:
  meta=json.loads(z.read('manifest.json'));files=meta['files']
  if meta.get('version')!=1 or 'private/portal.sqlite3' not in files:raise ValueError('Неподдерживаемая копия')
  for rel,digest in files.items():
   parts=Path(rel)
   if parts.is_absolute() or '..' in parts.parts or '\\' in rel:raise ValueError('Небезопасный путь')
   allowed=(len(parts.parts)==1 and parts.suffix in ('.py','.html','.css','.js','.png','.svg','.json','.ico','.jpg','.jpeg','.webp','.woff','.woff2')) or rel=='private/portal.sqlite3' or rel.startswith(('private/courses/','private/card-covers/','private/python-runtime/','private/winter-27/')) or (len(parts.parts)==2 and (parts.suffix=='.key' or parts.name=='test-key.sha256'))
   if not allowed or hashlib.sha256(z.read(rel)).hexdigest()!=digest:raise ValueError('Проверка архива не пройдена')
   target=p.ROOT/rel
   if target.is_symlink() or not target.resolve().is_relative_to(p.ROOT.resolve()):raise ValueError('Небезопасный путь назначения')
  with tempfile.TemporaryDirectory(dir=folder()) as work:
   snapshot=Path(work)/'restore.sqlite3';snapshot.write_bytes(z.read('private/portal.sqlite3'))
   with sqlite3.connect(snapshot) as db:
    if db.execute('pragma integrity_check').fetchone()[0]!='ok' or db.execute('pragma foreign_key_check').fetchone():raise ValueError('Проверка базы не пройдена')
   for rel in files:
    if rel=='private/portal.sqlite3' or rel in CONTROL_FILES:continue
    target=p.ROOT/rel;target.parent.mkdir(parents=True,exist_ok=True)
    # Pre-migration copies lack the host dispatcher. Keep the live guard in
    # that case so the owner can still reach the recovery/undo interface.
    if rel=='site_security.py' and b'backup_domain.dispatch' not in z.read(rel):continue
    temp=target.with_name(target.name+'.restore-tmp');temp.write_bytes(z.read(rel));temp.replace(target)
   with sqlite3.connect(snapshot) as src,sqlite3.connect(p.DB_PATH) as dst:src.backup(dst)
 return meta

def apply(name):
 with OP,file_lock():return _apply_unlocked(name)

def session_key(env):
 if env.get('backup.key'):return env['backup.key']
 import portal as p
 from http.cookies import SimpleCookie
 cookies=SimpleCookie();cookies.load(env.get('HTTP_COOKIE',''))
 token=cookies.get('__Host-kab205-admin')
 return p.digest(token.value) if token else ''

def challenge(env,action,name):
 token=secrets.token_urlsafe(32)
 with control() as db:
  db.execute('DELETE FROM challenges WHERE expires<?',(int(time.time()),))
  db.execute('INSERT INTO challenges VALUES(?,?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),action,name,session_key(env),int(time.time())+600))
 return token

def consume(env,token,action,name):
 with control() as db:
  db.execute('BEGIN IMMEDIATE')
  row=db.execute('SELECT * FROM challenges WHERE token=?',(hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
  if not row or row['expires']<=time.time() or row['action']!=action or row['name']!=name or row['session']!=session_key(env):raise ValueError('Подтверждение истекло. Повторите действие.')
  db.execute('DELETE FROM challenges WHERE token=?',(row['token'],))

def protected(name):
 state=undo_state()
 return bool(state and state['before_name']==name)

def delete(name):
 with OP,file_lock():
  if protected(name):raise ValueError('Эта копия нужна для отмены восстановления в течение 6 часов.')
  checked(name).unlink()
  import backup_notices,portal as p
  backup_notices.setup()
  with p.database() as db:db.execute('DELETE FROM backup_notices WHERE filename=?',(name,))

def execute_recovery(action,name):
 """Called only after quiescing requests. Every rollback first preserves live work."""
 import portal as p
 with p.database() as db:previous_revision=db.execute('SELECT coalesce(max(revision),0) FROM work_revision').fetchone()[0]
 before=create('before-undo' if action=='undo' else 'before-restore')
 try:
  apply(name)
  # Old browser tabs must not silently overwrite the restored point.
  with p.database() as db:
   # Restored credentials must not revive previously revoked sessions.
   for table in ('sessions','admin_sessions','admin_transfers','admin_claims'):
    db.execute('DELETE FROM '+table)
   db.execute("UPDATE password_requests SET status='rejected',salt=NULL,verifier=NULL,decided_by='portalowner',decided=? WHERE status IN ('draft','pending')",(int(time.time()),))

   epoch=max(int(time.time()*1000),previous_revision+1,db.execute('SELECT coalesce(max(revision),0) FROM work_revision').fetchone()[0]+1)
   accounts=[r[0] for r in db.execute('SELECT id FROM accounts UNION SELECT account_id FROM student_work UNION SELECT account FROM extra_work')]
   modules=['python']+[r[0] for r in db.execute('SELECT id FROM extra_courses')]
   db.executemany('INSERT INTO work_revision VALUES(?,?,?) ON CONFLICT(account,course) DO UPDATE SET revision=excluded.revision',((account,course,epoch) for account in accounts for course in modules))
   for table,key in [('student_work','account_id'),('extra_work','account')]:
    for row in db.execute('SELECT rowid AS saved_row,payload FROM '+table).fetchall():
     payload=json.loads(row['payload']);payload['__revision']=epoch
     db.execute('UPDATE '+table+' SET payload=? WHERE rowid=?',(json.dumps(payload,ensure_ascii=False),row['saved_row']))
  import backup_notices
  backup_notices.created(checked(before),'before-undo' if action=='undo' else 'before-restore')
  now=int(time.time())
  with control() as db:
   db.execute("UPDATE recovery SET status='superseded' WHERE status='available'")
   db.execute('INSERT INTO recovery(target,before_name,created,expires,status) VALUES(?,?,?,?,?)',(name,before,now,now+UNDO_WINDOW,'available' if action=='restore' else 'undone'))
 except Exception:
  apply(before)
  raise
 return before

def restart():
 import portal as p
 def reload():
  global MAINTENANCE
  try:os.execv(sys.executable,[sys.executable,str(p.ROOT/'admin_login.py')])
  except OSError:
   with LOCK:MAINTENANCE=False
 threading.Timer(2,reload).start()

def render(start,active,body,title='Резервные копии',status='200 OK'):
 import backup_domain
 return backup_domain.page(start,active,body,title,status)

CONFIRMATION_WORDS={'prune':'ОЧИСТИТЬ','restore':'ВОССТАНОВИТЬ','delete':'УДАЛИТЬ','undo':'ОТМЕНИТЬ'}

CONFIRMATION_SLIDER='''<style>
.backups-page .backup-confirmation{max-width:42rem;min-width:0;overflow-wrap:anywhere}
.backups-page .backup-confirmation input[type=range]{width:100%;max-width:100%;min-width:0;min-height:48px;padding:4px 0;background:transparent;border:0;accent-color:#105e52;cursor:pointer}
.backups-page .backup-confirmation input[type=range]:focus-visible{outline:3px solid #105e52;outline-offset:3px}
.backups-page .backup-confirmation .backup-actions{display:flex;flex-wrap:wrap;gap:12px}
.backups-page .backup-confirmation button:disabled{opacity:.55;cursor:not-allowed}
</style>
<label for="backup-confirm-slider">Подтверждаю выбранное действие</label>
<p id="backup-slider-help">Передвиньте ползунок с 0 до 100. С клавиатуры: стрелки или End после выбора ползунка.</p>
<input id="backup-confirm-slider" type="range" name="slider" min="0" max="100" step="1" value="0" autocomplete="off" aria-describedby="backup-slider-help backup-slider-status">
<input type="hidden" name="accepted" value="" autocomplete="off">
<p id="backup-slider-status" role="status" aria-live="polite">Действие не подтверждено: 0 из 100.</p>
<noscript><p>Для подтверждения действия включите JavaScript.</p></noscript>'''

CONFIRMATION_SCRIPT='''<script>
(()=>{
 const slider=document.getElementById('backup-confirm-slider'),form=slider.form;
 const accepted=form.elements.accepted,button=form.querySelector('button[type=submit]');
 const status=document.getElementById('backup-slider-status');
 let moved=false;
 function sync(){
  const ready=moved&&slider.value==='100';
  accepted.value=ready?'yes':'';button.disabled=!ready;
  slider.setCustomValidity(ready?'':'Передвиньте ползунок до 100 для подтверждения.');
  status.textContent=ready?'Действие подтверждено: 100 из 100.':'Действие не подтверждено: '+slider.value+' из 100.';
 }
 function reset(){moved=false;slider.value='0';form.elements.confirmation.value='';sync();}
 function update(event){if(event.isTrusted)moved=true;sync();}
 slider.addEventListener('input',update);slider.addEventListener('change',update);
 form.addEventListener('submit',event=>{sync();if(accepted.value!=='yes'){event.preventDefault();slider.reportValidity();}});
 form.addEventListener('reset',reset);
 window.addEventListener('pagehide',reset);window.addEventListener('pageshow',reset);
 reset();
})();
</script>'''

def route(env,start):
 import portal as p,backup_domain
 if not env.get('backup.key'):return backup_domain.connect(env,start)
 active=env.get('backup.owner')
 if not active or active['login']!='portalowner':return p.response(start,'Доступ запрещён','403 Forbidden')
 method=env.get('REQUEST_METHOD','GET');path=env.get('PATH_INFO','')
 if path=='/admin/backups/download':
  if method!='GET':return p.response(start,'','405 Method Not Allowed')
  name=parse_qs(env.get('QUERY_STRING','')).get('name',[''])[0]
  source=checked(name);handle=source.open('rb');size=os.fstat(handle.fileno()).st_size
  start('200 OK',[('Content-Type','application/zip'),('Content-Disposition','attachment; filename="'+name+'"'),('Content-Length',str(size)),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff')])
  def stream():
   try:
    while True:
     chunk=handle.read(256*1024)
     if not chunk:break
     yield chunk
   finally:handle.close()
  return stream()
 if method=='POST':
  if env.get('HTTP_ORIGIN')!=backup_domain.BASE:return p.response(start,'','403 Forbidden')
  n=int(env.get('CONTENT_LENGTH','0'))
  if not 0<n<4096:return p.response(start,'','400 Bad Request')
  values={k:v[0] for k,v in parse_qs(env['wsgi.input'].read(n).decode()).items()};action=values.get('action','');name=values.get('name','')
  if action=='create':create();return p.redirect(start,'/admin/backups')
  if action.endswith('-prepare'):
   kind=action[:-8]
   if kind not in CONFIRMATION_WORDS:raise ValueError('Неизвестное действие')
   if kind=='undo':
    state=undo_state()
    if not state:raise ValueError('Срок отмены истёк или восстановление уже отменено.')
    name=state['before_name']
   if kind=='prune':
    name='Старые резервные копии'
   else:checked(name)
   if kind=='delete' and protected(name):raise ValueError('Копия защищена на время отмены восстановления.')
   token=challenge(env,kind,name);word=CONFIRMATION_WORDS[kind]
   label={'prune':'Очистка старых копий','delete':'Удаление копии','restore':'Использовать / откатить базу','undo':'Отмена восстановления'}[kind]
   warning='Копия будет удалена с сервера.' if kind=='delete' else 'Текущее состояние будет заменено выбранной копией. Все текущие работы сначала сохранятся в отдельный архив. Пользователям потребуется войти заново.'
   if kind=='prune':warning='Удалить старые архивы? Останутся две последние исправные копии и защищённая копия для отмены восстановления, если она есть.'
   body='<p role="alert">'+warning+'</p><p>'+html.escape(name)+'</p><form method="post" class="backup-confirmation" autocomplete="off"><input type="hidden" name="action" value="'+kind+'-confirm"><input type="hidden" name="name" value="'+html.escape(name,quote=True)+'"><input type="hidden" name="token" value="'+token+'">'+CONFIRMATION_SLIDER+'<label>Введите '+word+'<input name="confirmation" required autocomplete="off" pattern="'+word+'"></label><div class="backup-actions"><button type="submit" class="secondary" disabled>Подтвердить</button><a class="button" href="/admin/backups">Отмена</a></div></form>'+CONFIRMATION_SCRIPT
   return render(start,active,body,label)
  if action.endswith('-confirm'):
   kind=action[:-8]
   if kind not in CONFIRMATION_WORDS:raise ValueError('Неизвестное действие')
   word=CONFIRMATION_WORDS[kind]
   if values.get('slider')!='100' or values.get('accepted')!='yes' or values.get('confirmation')!=word:raise ValueError('Требуется дополнительное подтверждение.')
   consume(env,values.get('token',''),kind,name)
   if kind=='prune':prune();return p.redirect(start,'/admin/backups')
   if kind=='delete':delete(name);return p.redirect(start,'/admin/backups')
   if kind=='undo':
    state=undo_state()
    if not state or state['before_name']!=name:raise ValueError('Срок отмены истёк или состояние изменилось.')
   checked(name)
   global MAINTENANCE
   with LOCK:
    MAINTENANCE=True
    if not LOCK.wait_for(lambda:ACTIVE<=1,timeout=60):
     MAINTENANCE=False;return p.response(start,'Дождитесь завершения запросов и повторите','409 Conflict')
   try:execute_recovery(kind,name)
   except Exception:
    with LOCK:MAINTENANCE=False
    raise
   restart()
   return render(start,active,'<p>Состояние восстановлено. Служба перезапускается; войдите заново через несколько секунд.</p><a class="button" href="/login">Войти</a>','Восстановление выполнено')
  raise ValueError('Неизвестное действие')
 if method!='GET':return p.response(start,'','405 Method Not Allowed')
 body='<p>Копия создаётся каждые 6 часов. При очистке сохраняются две последние исправные копии и действующая точка отмены восстановления. В архив входят база, работы и прогресс, приложение, модули и обложки. Копии находятся на этом сервере.</p><form method="post"><input type="hidden" name="action" value="create"><button>Создать точку восстановления</button></form><form method="post"><input type="hidden" name="action" value="prune-prepare"><button class="secondary">Очистить старые копии · оставить две</button></form>'
 state=undo_state()
 if state:
  deadline=dt.datetime.fromtimestamp(state['expires'],ZoneInfo('Europe/Moscow')).strftime('%d.%m %H:%M')
  body+='<section class="profile-card"><h2>Можно отменить восстановление</h2><p>До '+deadline+' МСК. Текущие работы перед отменой также будут сохранены в отдельную копию.</p><form method="post"><input type="hidden" name="action" value="undo-prepare"><button>Отменить восстановление</button></form></section>'
 body+='''<div class="backup-view-controls" role="group" aria-label="Вид резервных копий"><button type="button" data-backup-view="grid">Сетка</button><button type="button" data-backup-view="list">Список</button><button type="button" data-backup-view="blocks">Блоки</button></div><div class="backup-items" data-view="grid">'''
 for path in sorted(folder().glob('*.zip'),reverse=True):
  try:
   checked(path.name)
   with zipfile.ZipFile(path) as z:meta=json.loads(z.read('manifest.json'))
   counts=meta['counts'];name=html.escape(path.name,quote=True)
   works=int(counts['student_work'])+int(counts.get('extra_work',0))
   body+='<article class="profile-card">'+ui_art.backup(path.name,meta)+'<h2>'+html.escape(meta['created'][:19].replace('T',' '))+' МСК</h2><p>'+str(round(path.stat().st_size/1048576,1))+' МБ · Всего работ: '+str(works)+'</p><div class="backup-actions"><a class="button" href="/admin/backups/download?name='+quote(path.name)+'">Скачать</a>'
   for kind,label in [('restore','Использовать / откатить базу'),('delete','Удалить')]:
    if kind=='delete' and protected(path.name):continue
    body+='<form method="post"><input type="hidden" name="action" value="'+kind+'-prepare"><input type="hidden" name="name" value="'+name+'"><button class="secondary">'+label+'</button></form>'
   body+='</div>'+('<p class="hint">Защищена для отмены восстановления.</p>' if protected(path.name) else '')+'</article>'
  except (ValueError,KeyError,zipfile.BadZipFile):continue
 body+='''</div><script>(()=>{const box=document.querySelector('.backup-items');if(!box)return;const buttons=[...document.querySelectorAll('[data-backup-view]')];function set(mode){if(!['grid','list','blocks'].includes(mode))mode='grid';box.dataset.view=mode;buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.backupView===mode)));try{localStorage.setItem('backup-view',mode)}catch{}}buttons.forEach(b=>b.onclick=()=>set(b.dataset.backupView));let mode='grid';try{mode=localStorage.getItem('backup-view')||mode}catch{}set(mode)})();</script>'''
 return render(start,active,body)

def wrap(env,start,app):
 import portal as p
 global ACTIVE
 with LOCK:
  if MAINTENANCE:return p.response(start,'Выполняется восстановление. Повторите сохранение через несколько секунд.','503 Service Unavailable',headers=[('Retry-After','5')])
  ACTIVE+=1
 try:
  if env.get('PATH_INFO') in ('/admin/backups','/admin/backups/download'):
   try:return route(env,start)
   except (ValueError,KeyError,zipfile.BadZipFile) as error:return p.response(start,html.escape(str(error)),'400 Bad Request')
  return app(env,start)
 finally:
  with LOCK:ACTIVE-=1;LOCK.notify_all()

if __name__=='__main__':print(prune() if '--prune' in sys.argv else create('daily'))

