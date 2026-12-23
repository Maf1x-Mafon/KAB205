import json
from datetime import datetime
from zoneinfo import ZoneInfo
from http.cookies import SimpleCookie, CookieError
from urllib.parse import parse_qs
import portal as p
import seasons

def setup():
 import winter_gallery
 winter_gallery.setup()
 import valentines
 valentines.setup()
 with p.database() as db:
  db.execute('CREATE TABLE IF NOT EXISTS portal_appearance(id INTEGER PRIMARY KEY CHECK(id=1),mode TEXT NOT NULL,animation INTEGER NOT NULL)')
  db.execute("INSERT OR IGNORE INTO portal_appearance VALUES(1,'calendar',1)")
def settings():
 with p.database() as db:
  r=db.execute('SELECT mode,animation FROM portal_appearance WHERE id=1').fetchone()
  flags=db.execute('SELECT students,teachers FROM winter_audience WHERE id=1').fetchone()
 return {'mode':r['mode'],'animation':bool(r['animation']),'students':bool(flags[0]),'teachers':bool(flags[1])}

_MANAGERS = ('owner','admin')

def _staff_role(who):
 if not who or who[0]!='staff':return None
 import owner_accounts
 profile=owner_accounts.profile(who[1])
 return profile['role'] if profile and not profile['disabled'] else None

def permitted(who):
 return _staff_role(who) in _MANAGERS

def active(cfg):
 return seasons.current(cfg)=='winter'

def light_key(who):
 # One browser can be shared by multiple students. The disk uses the same identity.
 return 'winter_portal_lights_'+p.digest(who[0]+':'+str(who[1]))[:20]

def lit(key,legacy=False):
 import community
 try:
  cookies=SimpleCookie((community.REQUEST.get() or {}).get('HTTP_COOKIE',''))
  value=cookies.get(key)
  if value is None and legacy:value=cookies.get('winter_portal_lights')
  return not value or value.value!='off'
 except CookieError:return True

def hat():
 return (p.ROOT/'winter-cap.svg').read_text()

def entry(body):
 head,marker,tail=body.partition('<aside class="cover">')
 original,sep,form=tail.partition('</aside>')
 title=original.partition('<div class="cover-copy">')[2].partition('</div>')[0]
 if not (marker and sep and title):return body
 cfg=settings()
 theme=seasons.current(cfg)
 if not theme:return body
 if theme!='winter':return seasons.entry(head,form,title,theme,cfg)
 title=title.replace('И промт-инжинирингу','и промпт-инжинирингу')
 hero=((p.ROOT/'tree-login.html').read_text()
       .replace('<!--winter-hat-->',hat())
       .replace('<!--winter-title-->',title))
 if not cfg['animation']:hero=hero.replace('data-lights="on"','data-lights="static"')
 return head.replace('<main class="auth">','<main class="auth winter-entry">')+hero+(p.ROOT/'frost.html').read_text()+form

def decor(*,module=False,cards=False):
 import community
 who=community.identity(community.REQUEST.get() or {})
 if not who:
  # Viewers have no community or disk identity. Only look up their display preference.
  import management
  viewer=management.ADMIN_CONTEXT.get()
  if not viewer:return ''
  who=('staff',viewer['login'])
  role=_staff_role(who)
  if role!='external':return ''
 else:
  role=_staff_role(who)
 if who[0]!='student' and role not in (*_MANAGERS,'teacher','external'):return ''
 cfg=settings()
 theme=seasons.current(cfg)
 if not theme:return ''
 if who[0]=='student' and not cfg['students'] or role=='teacher' and not cfg['teachers']:return ''
 if theme!='winter':return seasons.decor(theme,module,cards,cfg)
 key=light_key(who)
 options=json.dumps(dict(module=module,animation=cfg['animation'],key=key,lit=lit(key,role in _MANAGERS)))
 return ((p.ROOT/'winter-ribbon.html').read_text()
         .replace('__WINTER_OPTIONS__',options)
         .replace('<!--winter-switch-->',(p.ROOT/'winter-switch.html').read_text() if not module else '')
         .replace('<!--winter-hat-->',hat() if not module else '')
         .replace('<!--winter-art-->',(p.ROOT/'winter-cards.html').read_text() if cards else ''))+(p.ROOT/'frost.html').read_text()

def route(env,start,who):
 if env.get('PATH_INFO')!='/account-ui/appearance':return None
 import community
 if not permitted(who):return community.reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
 error=''
 if env['REQUEST_METHOD']=='POST':
  try:
   size=int(env.get('CONTENT_LENGTH') or 0)
   if size>4096:raise ValueError('Слишком большой запрос.')
   data=parse_qs(env['wsgi.input'].read(size).decode());mode=data.get('mode',[''])[0]
   if mode not in ('calendar','on','off'):raise ValueError('Выберите режим.')
   if mode=='on':
    choice=data.get('theme',['winter'])[0]
    if choice not in seasons.THEMES:raise ValueError()
    if choice!='winter':mode='festival:'+choice
   with p.database() as db:
    db.execute('UPDATE portal_appearance SET mode=?,animation=? WHERE id=1',(mode,int(data.get('animation',['0'])[0]=='1')))
    if _staff_role(who)=='owner' and data.get('audience')==['1']:
     db.execute('UPDATE winter_audience SET students=?,teachers=? WHERE id=1',(int(data.get('students')==['1']),int(data.get('teachers')==['1'])))
   return p.redirect(start,'/account-ui/appearance?saved=1')
  except (ValueError,UnicodeError):error='<p role="alert">Не удалось сохранить настройки.</p>'
 cfg=settings()
 option_tags=''.join('<label class="season-choice"><input type="radio" name="mode" value="'+mode+'"'+(' checked' if cfg['mode']==mode or (mode=='on' and cfg['mode'].startswith('festival:')) else '')+'><span><strong>'+title+'</strong><small>'+help_text+'</small></span></label>' for mode,title,help_text in [('calendar','По календарю','Автоматически по московскому времени'),('on','Выбрать вручную','Показывать выбранную тему до смены режима'),('off','Выключить','Обычный вид портала и страницы входа')])
 saved='<p role="status">Настройки сохранены</p>' if 'saved=1' in env.get('QUERY_STRING','') else ''
 out=(seasons.settings_ui(cfg).replace('<!--message-->',error+saved)
      .replace('<!--choices-->',option_tags).replace('__ANIMATION__','checked' if cfg['animation'] else ''))
 audience=''
 if _staff_role(who)=='owner':
  audience='<input type="hidden" name="audience" value="1">'
  for name,label in [('students','Студенты'),('teachers','Преподаватели СПО')]:
   audience+='<label class="season-motion"><span><strong>'+label+'</strong><small>Оформление во всех вкладках и модулях</small></span><input type="checkbox" name="'+name+'" value="1" role="switch" '+('checked' if cfg[name] else '')+'></label>'
 import winter_gallery
 out=out.replace('<!--audience-->',audience).replace('</main>',winter_gallery.panel(moderate=True)+'</main>',1)
 return p.response(start,p.page('Внешний вид',out))

def bauble(env,start):
 import re
 filename=env['PATH_INFO'][len('/winter-27/'):]
 if env['REQUEST_METHOD'] not in ('GET','HEAD') or not re.fullmatch(r'(?:(?:home|yard|childhood|comic|fairy_tale|geek|party)-[0-9]{1,3}|left|right|top)\.webp',filename):
  return p.response(start,b'','404 Not Found')
 file=p.ROOT/'private'/'winter-27'/filename
 if not file.is_file() or file.is_symlink():return p.response(start,b'','404 Not Found')
 start('200 OK',[('Content-Type','image/webp'),('Content-Length',str(file.stat().st_size)),
                 ('Cache-Control','public, max-age=604800'),('X-Content-Type-Options','nosniff'),
                 ('Cross-Origin-Resource-Policy','same-origin')])
 return [file.read_bytes()] if env['REQUEST_METHOD']=='GET' else []
