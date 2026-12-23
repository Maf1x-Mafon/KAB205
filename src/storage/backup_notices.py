"""Restore-point notices, restricted to the backup operator."""
import html,time
import portal as p

def allowed(active):
 return bool(active and active['login']=='portalowner')

def setup():
 with p.database() as db:
  db.execute("CREATE TABLE IF NOT EXISTS backup_notices (id INTEGER PRIMARY KEY, filename TEXT NOT NULL UNIQUE, created INTEGER NOT NULL, kind TEXT NOT NULL, size INTEGER NOT NULL, seen INTEGER NOT NULL DEFAULT 0)")

def created(path,kind):
 setup()
 with p.database() as db:
  db.execute("INSERT OR IGNORE INTO backup_notices(filename,created,kind,size) VALUES(?,?,?,?)",(path.name,int(time.time()),kind,path.stat().st_size))
  db.execute("DELETE FROM backup_notices WHERE created<?",(int(time.time())-72*3600,))

def rows(active):
 if not allowed(active):return []
 setup()
 with p.database() as db:
  return db.execute("SELECT * FROM backup_notices WHERE created>=? ORDER BY id DESC",(int(time.time())-72*3600,)).fetchall()

def count(active):
 return sum(not r['seen'] for r in rows(active))

def mark_seen(active,through):
 if not allowed(active):return False
 setup()
 with p.database() as db:db.execute("UPDATE backup_notices SET seen=1 WHERE id<=?",(through,))
 return True

def clear(active,through):
 if not allowed(active):return False
 setup()
 with p.database() as db:db.execute('DELETE FROM backup_notices WHERE id<=?',(through,))
 return True

def section(active):
 if not allowed(active):return ''
 import management as m
 notices=rows(active)
 out='<section class="backup-notifications"><h2>Точки восстановления</h2>'
 if not notices:return out+'<p>Новых точек восстановления пока нет.</p></section>'
 out+='<form method="post"><input type="hidden" name="action" value="backup-notices-clear"><input type="hidden" name="through" value="'+str(notices[0]['id'])+'"><button class="secondary">Очистить все уведомления</button><small> Архивы и заявки останутся.</small></form>'
 if any(not r['seen'] for r in notices):
  out+='<form method="post"><input type="hidden" name="action" value="backup-notices-read"><input type="hidden" name="through" value="'+str(max(r['id'] for r in notices))+'"><button>Отметить прочитанными</button></form>'
 labels={'daily':'По расписанию','manual':'Вручную','before-restore':'Перед восстановлением','before-undo':'Перед отменой восстановления'}
 for r in notices:
  out+='<article class="module reset-request"><div class="module-body"><h3>Создана точка восстановления'+(' · Новое' if not r['seen'] else '')+'</h3><p>'+html.escape(m.date_label(r['created']))+' · '+labels.get(r['kind'],'Резервная копия')+' · '+format(r['size']/1048576,'.1f')+' МБ</p><p class="hint">Сохранены база данных, работы студентов и файлы сайта.</p><a class="button" href="/admin/backups">К резервным копиям</a></div></article>'
 return out+'</section>'
