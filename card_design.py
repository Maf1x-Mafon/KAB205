"""Shared module-card presentation, editable by the two designated teachers."""
import base64,colorsys,ctypes,ctypes.util,hashlib,html,json,re,secrets,time,unicodedata
from pathlib import Path
from functools import lru_cache

EDITORS={'portalowner','staffmember','staffalias'}
DEFAULT={'background':'#12100e','titleColor':'#ffe0a6','accent':'#f1a627','pattern':'waves','height':160,'overlay':25,'fit':'cover','focusX':50,'focusY':50,'titleX':35,'titleY':50,'titleWidth':62,'titleSize':26,'titleAlign':'left','numberX':88,'numberY':50,'numberSize':64,'showNumber':True,'heading':'','image':''}
# Legacy rows without a source flag remain custom, even when they have no image.
DEFAULT.update({'source':'custom','scale':100})
NUMBERS={'height':(120,280),'overlay':(0,85),'scale':(50,200),'focusX':(0,100),'focusY':(0,100),'titleX':(0,100),'titleY':(0,100),'titleWidth':(25,82),'titleSize':(18,38),'numberX':(0,100),'numberY':(0,100),'numberSize':(32,100)}

@lru_cache(maxsize=256)
def generated_cover(title,light=False):
 """Deterministic local artwork. User text is never interpolated into SVG."""
 normalized=unicodedata.normalize('NFC',title).strip()
 digest=hashlib.sha256(normalized.encode('utf-8')).digest()
 words=normalized.casefold().replace('ё','е')
 # Planning takes precedence over AI in titles describing an AI adoption plan.
 if re.search(r'план|планирован|planning|roadmap|workflow|\bplan\b',words):category='planning'
 elif re.search(r'python|питон|программ|programming|coding|разработк|\bcode\b',words):category='programming'
 elif re.search(r'\b(?:ai|llms?|ии|gpt|ml)\b|искусствен|интеллект|нейро|языков\w* модел|neural|machine learning|language models?',words):category='ai'
 elif re.search(r'устройств|систем|комплекс|архитектур|компьютер|вычислит|hardware|motherboard|computer|architecture|\bsystems?\b',words):category='systems'
 else:category='general'
 background=('#211309','#25170b','#29180a')[digest[0]%3]
 accent=('#ffb52e','#ffc247','#ffce5c')[digest[1]%3]
 end='#71340e'
 if light:
  background,end,accent={
   'programming':('#f3fcf8','#bee8e0','#29736c'),
   'planning':('#fffbef','#fddacc','#943e30'),
   'systems':('#fff5ed','#efd8e9','#784969'),
   'ai':('#f3f7ff','#d0e0fc','#354e91'),
   'general':('#fff9ec','#fae2b9','#8c5220')
  }['systems' if 'linux' in words else category]
 oskit={'windows 11 26h2 pro for workstations':0,'windows server 2025':1,'итоговое тестирование · linux и windows':2}.get(words)
 if oskit is not None:
  background,end,accent=([('#f0f8ff','#b9dafa','#225b9c'),('#effaf9','#b5e7db','#10645c'),('#fff7eb','#ffe1b5','#874117')] if light else [('#102445','#234e8b','#86ccff'),('#0b2e38','#135450','#79e9c7'),('#361e22','#753731','#ffcb78')])[oskit]
 parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="600" viewBox="0 0 1200 600"><defs><linearGradient id="wash" x2="1" y2="1"><stop stop-color="{background}"/><stop offset="1" stop-color="{end}"/></linearGradient></defs><path fill="url(#wash)" d="M0 0h1200v600H0z"/>']
 # Thick motifs sit above/below the title and left of the number. Keep them
 # inside y=60..540: cover crops 60px at each edge on a 400x160 card.
 def path(d,width=8,opacity=1):
  parts.append(f'<path d="{d}" fill="none" stroke="{accent}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity}"/>')
 def rect(x,y,w,h,r=16):
  parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{background}" stroke="{accent}" stroke-width="7"/>')
 def dot(x,y,r=10):
  parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{accent}"/>')
 for i in range(12):
  x=60+i*98;y=100+digest[2+i]%400
  path(f'M{x} {y}h24m-12 -12v24',2,.16)
 if oskit==0:
  rect(112,104,676,340,25)
  path('M113 386H786M395 450l-15 56h140l-15-56M313 506h274',12)
  path('M115 159H785',5,.6)
  for x in (147,171,195):dot(x,131,6)
  for x in (358,458):
   for y in (185,277):parts.append(f'<rect x="{x}" y="{y}" width="86" height="80" fill="{accent}" rx="4"/>')
  path('M151 222h116m-116 32h68m408 78h89m-38-32h38',7,.44)
 elif oskit==1:
  for y in (88,210,332):
   rect(160,y,570,101,20)
   for x in (210,248,286):dot(x,y+50,10)
   for x in range(490,700,25):path(f'M{x} {y+33}v34',7,.68)
  path('M445 436v58M128 494h638',10)
  for x in (128,445,766):dot(x,494,17)
 elif oskit==2:
  rect(171,103,414,404,26);rect(287,80,180,57,15)
  for y in (201,302,403):
   path(f'M232 {y}l18 18 39-43',12)
   path(f'M327 {y}h180',10,.68)
  parts.append(f'<circle cx="686" cy="346" r="129" fill="{background}" stroke="{accent}" stroke-width="10"/>')
  path('M686 217v-47m-36 0h72m62 86 30-30m-12-11 24 24M686 267v79l53 34',13)
  dot(686,346,14)
 elif light and 'linux' in words:
  rect(96,102,794,396,28)
  path('M96 181H890',6,.65)
  for x in (136,171,206):dot(x,143,9)
  path('M203 255l65 58-65 58m105 0h110',20)
  path('M197 434h270m35 0h168m32 0h65',10,.42)
  for y,w in [(258,196),(309,146),(360,110)]:path(f'M544 {y}h{w}',10,.6)
 elif category=='programming':
  # Terminal chrome, code lines and oversized bracket glyphs use only paths.
  rect(80,102,850,396,24)
  path('M80 172H930',5,.65)
  for x in (116,146,176):dot(x,138,7)
  path('M140 220l-42 40 42 40m95 -80 42 40-42 40m-45 -52-30 80',12)
  path('M320 230h140m30 0h95m-265 38h90m28 0h190',9,.75)
  path('M130 414l26 22-26 22m53 0h58',10)
  for i in range(3):
   x=330+i*150;length=70+digest[15+i]%54
   path(f'M{x} 444h{length}',8,.7)
  path('M735 218l-28 28 28 28m68 -56 28 28-28 28m-25 -62-24 70',9,.8)
 elif category=='ai':
  # A connected neural network fans into a large pinned processor.
  layers=((100,(142,300,458)),(290,(110,230,370,490)),(485,(160,300,440)))
  for (x,ys),(nx,nys) in zip(layers,layers[1:]):
   for y in ys:
    for ny in nys:path(f'M{x} {y}L{nx} {ny}',4,.35)
  for x,ys in layers:
   for y in ys:
    dot(x,y,18);parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{background}"/>')
  for y in (160,300,440):path(f'M485 {y}L610 300',6,.65)
  rect(640,175,250,250,22);rect(690,225,150,150,12)
  for i in range(6):
   p=660+i*42;q=195+i*42
   path(f'M{p} 145v30m0 250v30M610 {q}h30m250 0h30',7)
  path('M728 300h74m-37 -37v74m-58 -95 116 116m-116 0 116 -116',5,.8)
 elif category=='systems':
  # Motherboard frame, CPU pins, memory slots and right-angle bus traces.
  rect(62,92,900,416,22);rect(155,191,220,220,18);rect(201,237,128,128,10)
  for i in range(6):
   x=175+i*36;y=211+i*36
   path(f'M{x} 167v24m0 220v24M131 {y}h24m220 0h24',6)
  for i in range(3):
   x=600+i*94
   rect(x,126,48,174,6)
   for y in (148,180,212,244,276):path(f'M{x+12} {y}h24',4,.7)
  for i in range(4):
   y=342+i*42;end=540+i*102
   path(f'M399 {y-96}H{end}V{y}H890',6,.85)
   dot(890,y,7)
  for x in (88,936):
   for y in (118,482):dot(x,y,8)
 else:
  # Flowchart and plan sheet also provide a useful fallback for other titles.
  path('M250 168h120v-30h140m-140 30v268h140m180 -298h65v298h-65',9,.8)
  path('M493 121l17 17-17 17m0 264 17 17-17 17',7)
  rect(86,112,164,112);rect(510,88,180,100);rect(510,386,180,100)
  path('M123 169l20 20 46 -49M546 116h108m-108 38h75M546 415h108m-108 38h75',8)
  # Gear teeth around a plan/checklist hub remain legible at card size.
  parts.append(f'<g transform="translate(823 210)" stroke="{accent}" stroke-width="12" stroke-linecap="round">')
  for angle in range(0,360,45):parts.append(f'<path d="M0 -49v-20" transform="rotate({angle})"/>')
  parts.append(f'<circle r="45" fill="{background}"/><circle r="16" fill="{background}"/></g>')
 parts.append('</svg>')
 data='data:image/svg+xml;base64,'+base64.b64encode(''.join(parts).encode()).decode('ascii')
 return {'image':data,'background':background,'titleColor':'#fff3d6','accent':accent,'category':category}

def generated_design(title):
 art=generated_cover(title)
 return {**DEFAULT,**{key:art[key] for key in ('background','titleColor','accent')},'source':'generated'}

# Kept in this module to avoid competing edits to portal.css. Image and overlay
# are independent layers: scale cannot expose an undimmed strip of the image.
COVER_CSS='''<style>
.custom-module-cover>.card-cover-image{position:absolute;inset:0;z-index:0;pointer-events:none;background-repeat:no-repeat;background-size:var(--cover-fit,cover);background-position:var(--cover-focus-x,50%) var(--cover-focus-y,50%);transform:scale(var(--cover-scale,1));transform-origin:var(--cover-focus-x,50%) var(--cover-focus-y,50%)}
.custom-module-cover>.card-cover-shade{position:absolute;inset:0;z-index:0;pointer-events:none;background:rgb(0 0 0 / var(--cover-overlay,.25))}

html[data-theme=light] .custom-module-cover[data-generated = true][style*="--day-art"]:not([data-winter-card]){
  --cover-bg:#fff9ed!important;--cover-title:#14263a!important;--cover-accent:var(--day-ink)!important;
  background:#fff9ed!important;
}
html[data-theme=light] .custom-module-cover[data-generated = true][style*="--day-art"]:not([data-winter-card])>.card-cover-image{background-image:var(--day-art)!important;filter:none!important}
html[data-theme=light] .custom-module-cover[data-generated = true][style*="--day-art"]:not([data-winter-card])>.card-cover-shade{background:linear-gradient(90deg,#ffffffed,#ffffffa6 60%,#ffffff24)!important;opacity:var(--day-shade,1)!important}
html[data-theme=light] .custom-module-cover[data-generated = true][style*="--day-art"]:not([data-winter-card])>.cover-title{color:#172938!important;text-shadow:none!important}
html[data-theme=light] .custom-module-cover[data-generated = true][style*="--day-art"]:not([data-winter-card])>.cover-number{color:var(--day-ink)!important;text-shadow:none!important;opacity:1!important}

html[data-theme=light] .student-dashboard .cards .custom-module-cover[data-generated = true]:not([data-winter-card])>.cover-title{display:var(--day-duplicate,block)!important}
html[data-theme=light] .custom-module-cover[data-generated = true]:not([data-winter-card]) a.module-card-gear{color:#2f3c4b!important;background:#ffffffd9!important;border-color:#263e5622!important}
.custom-module-cover>.card-cover-image[hidden],.custom-module-cover>.card-cover-shade[hidden]{display:none}
</style>'''


def setup():
 import portal as p
 with p.database() as db:db.execute('CREATE TABLE IF NOT EXISTS module_card_design(course TEXT PRIMARY KEY,config TEXT NOT NULL,updated INTEGER NOT NULL,editor TEXT NOT NULL)')

def can_edit(active=None):
 if active is None:
  import management as m
  active=m.ADMIN_CONTEXT.get()
 return bool(active and active['login'] in EDITORS)

def metadata(course):
 import portal as p
 with p.database() as db:
  if course=='python':
   row=db.execute('SELECT title,description FROM module_meta WHERE id=1').fetchone()
   return {'title':row[0],'description':row[1],'number':1,'settings':'/admin/module?view=settings'}
  rows=db.execute('SELECT id,title,description FROM extra_courses ORDER BY rowid').fetchall()
  for i,row in enumerate(rows):
   import academic
   if row['id']==course:return {'title':row['title'],'description':row['description'],'number':academic.number(db,course),'settings':'/admin/courses/'+course+'?view=settings'}
 return None

def get(course,title=None):
 import portal as p
 with p.database() as db:row=db.execute('SELECT config FROM module_card_design WHERE course=?',(course,)).fetchone()
 if row:
  try:
   stored=json.loads(row[0]);value=clean(stored)
   image=stored.get('image','')
   if isinstance(image,str) and re.fullmatch(r'[a-f0-9]{64}\.webp',image):value['image']=image
   return value
  except (ValueError,TypeError):pass
 if title is None:
  meta=metadata(course);title=meta['title'] if meta else course
 return generated_design(title)

def clean(value):
 if not isinstance(value,dict):raise ValueError('Некорректные настройки')
 out=dict(DEFAULT)
 for key in ('background','titleColor','accent'):
  val=value.get(key,DEFAULT[key])
  if not isinstance(val,str) or not re.fullmatch('#[a-fA-F0-9]{6}',val):raise ValueError('Проверьте цвета')
  out[key]=val
 for key,(low,high) in NUMBERS.items():
  val=value.get(key,DEFAULT[key])
  if isinstance(val,bool) or not isinstance(val,(float,int)) or not low<=val<=high:raise ValueError('Проверьте положение и размеры текста')
  out[key]=round(val,2)
 for key,allowed in [('source',('custom','generated')),('pattern',('waves','gradient','solid')),('fit',('cover','contain','stretch')),('titleAlign',('left','center','right'))]:
  val=value.get(key,DEFAULT[key])
  if val not in allowed:raise ValueError('Проверьте оформление')
  out[key]=val
 heading=value.get('heading','')
 if not isinstance(heading,str) or len(heading)>100:raise ValueError('Текст обложки — не более 100 символов')
 show_number=value.get('showNumber',True)
 if not isinstance(show_number,bool):raise ValueError('Проверьте отображение номера')
 out['heading']=heading.strip();out['showNumber']=show_number
 return out

@lru_cache(maxsize=1)
def webp_library():
 name=ctypes.util.find_library('webp')
 if not name:raise ValueError('Обработка изображения временно недоступна')
 lib=ctypes.CDLL(name)
 lib.WebPGetInfo.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int)];lib.WebPGetInfo.restype=ctypes.c_int
 lib.WebPDecodeRGBA.argtypes=lib.WebPGetInfo.argtypes;lib.WebPDecodeRGBA.restype=ctypes.c_void_p
 lib.WebPEncodeRGBA.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_float,ctypes.POINTER(ctypes.c_void_p)];lib.WebPEncodeRGBA.restype=ctypes.c_size_t
 lib.WebPFree.argtypes=[ctypes.c_void_p];lib.WebPFree.restype=None
 return lib

def image_bytes(data):
 if not isinstance(data,str) or not data.startswith('data:image/webp;base64,') or len(data)>2200000:raise ValueError('Загрузите изображение заново')
 try:raw=base64.b64decode(data.split(',',1)[1],validate=True)
 except ValueError:raise ValueError('Не удалось прочитать изображение')
 lib=webp_library();buf=ctypes.create_string_buffer(raw);w=ctypes.c_int();h=ctypes.c_int()
 if not lib.WebPGetInfo(buf,len(raw),ctypes.byref(w),ctypes.byref(h)):raise ValueError('Некорректное изображение')
 if not 1<=w.value<=2048 or not 1<=h.value<=2048 or w.value*h.value>4000000:raise ValueError('Слишком большое разрешение изображения')
 pixels=lib.WebPDecodeRGBA(buf,len(raw),ctypes.byref(w),ctypes.byref(h))
 if not pixels:raise ValueError('Не удалось обработать изображение')
 target=ctypes.c_void_p()
 try:
  size=lib.WebPEncodeRGBA(pixels,w.value,h.value,w.value*4,ctypes.c_float(82),ctypes.byref(target))
  if not size or size>1500000:raise ValueError('Изображение слишком сложное: уменьшите его размер')
  return ctypes.string_at(target,size),w.value,h.value
 finally:
  lib.WebPFree(pixels)
  if target:lib.WebPFree(target)

def cover(course,title,number,gear=False):
 design=get(course,title)
 image='/card-covers/'+design['image'] if design['image'] else (generated_cover(title)['image'] if design['source']=='generated' else '')
 attrs={
 '--cover-bg':design['background'],'--cover-title':design['titleColor'],'--cover-accent':design['accent'],
 '--cover-height':str(design['height'])+'px','--cover-overlay':str(design['overlay']/100),
 '--cover-focus-x':str(design['focusX'])+'%','--cover-focus-y':str(design['focusY'])+'%',
 '--cover-title-x':str(design['titleX'])+'%','--cover-title-y':str(design['titleY'])+'%',
 '--cover-title-width':str(design['titleWidth'])+'%','--cover-title-size':str(design['titleSize'])+'px',
 '--cover-number-x':str(design['numberX'])+'%','--cover-number-y':str(design['numberY'])+'%',
 '--cover-number-size':str(design['numberSize'])+'px','--cover-align':design['titleAlign'],
 '--cover-fit':'100% 100%' if design['fit']=='stretch' else design['fit'],'--cover-scale':str(design['scale']/100)}
 if design['source']=='generated' and not design['image']:
  day=generated_cover(title,True)
  attrs['--day-art']='url("'+day['image']+'")'
  attrs['--day-ink']=day['accent']
  if not design['heading'] or design['heading']==title:
   attrs['--day-duplicate']='none'
   attrs['--day-shade']='0'
 style=';'.join(k+':'+v for k,v in attrs.items())
 if image:style+=';background-image:none'
 image_style='background-image:url("'+image+'")' if image else ''
 hidden='' if image else ' hidden'
 out=COVER_CSS+'<div class="thumb module-cover custom-module-cover" data-generated="'+str(design['source']=='generated').lower()+'" data-pattern="'+design['pattern']+'" style="'+html.escape(style,quote=True)+'"><div class="card-cover-image" aria-hidden="true" style="'+html.escape(image_style,quote=True)+'"'+hidden+'></div><div class="card-cover-shade" aria-hidden="true"'+hidden+'></div><span class="cover-title">'+html.escape(design['heading'] or title)+'</span><b class="cover-number"'+('' if design['showNumber'] else ' hidden')+'>'+str(number).zfill(2)+'</b>'
 if gear and can_edit():
  settings='/admin/module?view=settings' if course=='python' else '/admin/courses/'+course+'?view=settings'
  out+='<a class="module-card-gear" href="'+settings+'#card-design" title="Оформление карточки" aria-label="Оформление карточки '+html.escape(title,quote=True)+'"><svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9.5 3-.8 2.2-2 .9-2.2-.5L2 10l1.5 1.7v2.2L2 15.6l2.5 4.3 2.2-.5 2 .9L9.5 22h5l.8-1.7 2-.9 2.2.5 2.5-4.3-1.5-1.7v-2.2L22 10l-2.5-4.4-2.2.5-2-.9L14.5 3z"/><circle cx="12" cy="12.5" r="3.3"/></svg></a>'
 return out+'</div>'

def editor(course):
 import portal as p
 if not can_edit():return ''
 meta=metadata(course)
 if not meta:return ''
 config=get(course,meta['title'])
 def colour(name,label):
  return '<label class="card-color-label">'+label+'<input type="color" name="'+name+'" value="'+config[name]+'"></label>'
 def slider(name,label):
  low,high=NUMBERS[name]
  return '<label>'+label+' <output data-value="'+name+'">'+str(config[name])+'</output><input type="range" name="'+name+'" min="'+str(low)+'" max="'+str(high)+'" value="'+str(config[name])+'"></label>'
 payload=json.dumps({'course':course,'config':config,'title':meta['title'],'number':meta['number'],'generated':generated_cover(meta['title']),'generatedConfig':generated_design(meta['title'])},ensure_ascii=False).replace('<','\\u003c')
 out='<section class="profile-card card-design-editor" id="card-design"><h2>Оформление карточки</h2><p class="hint">Общее оформление модуля для студентов и преподавателей. Перетаскивайте заголовок и номер на обложке; точное положение можно задать ползунками. Изменения появятся на сайте после сохранения.</p><div class="card-design-preview-toolbar"><span>Предпросмотр</span><button type="button" data-preview-width="fluid" aria-pressed="true">Компьютер</button><button type="button" data-preview-width="320" aria-pressed="false">Телефон</button></div><div class="card-design-preview-space"><article class="module card-design-preview">'+cover(course,meta['title'],meta['number'])+'<div class="module-body"><h3>'+html.escape(meta['title'])+'</h3><p>'+html.escape(meta['description'])+'</p></div></article></div><p class="card-drag-hint">Заголовок и номер: перетащите пальцем или мышью. С клавиатуры — стрелками, Shift для большого шага.</p><form id="card-design-form"><div class="card-design-fields"><label class="card-design-upload">Фоновое изображение<input type="file" id="card-cover-file" accept="image/png,image/jpeg,image/webp"><span class="hint">Рекомендуем 1600 × 900 px, JPG, PNG или WebP, до 10 МБ. Изображение автоматически уменьшается и сжимается. При заполнении края могут обрезаться: важные детали размещайте ближе к центру.</span><button type="button" id="remove-card-image" class="secondary">Убрать изображение</button></label><div class="card-colors">'+colour('background','Фон')+colour('titleColor','Текст')+colour('accent','Акцент')+'</div><label>Фон без изображения<select name="pattern"><option value="waves">Линии</option><option value="gradient">Градиент</option><option value="solid">Однотонный</option></select></label><label>Размещение изображения<select name="fit"><option value="cover">Заполнить обложку с обрезкой</option><option value="contain">Показать изображение целиком</option></select></label>'+slider('height','Высота обложки, px')+slider('overlay','Затемнение, %')+slider('focusX','Фокус изображения по горизонтали, %')+slider('focusY','Фокус изображения по вертикали, %')+'<label class="card-wide-field">Текст на обложке<input name="heading" maxlength="100" placeholder="'+html.escape(meta['title'],quote=True)+'" value="'+html.escape(config['heading'],quote=True)+'"><span class="hint">Пустое поле — название модуля.</span></label>'+slider('titleSize','Размер заголовка, px')+slider('titleWidth','Ширина заголовка, %')+slider('titleX','Положение заголовка по горизонтали, %')+slider('titleY','Положение заголовка по вертикали, %')+'<label>Выравнивание заголовка<select name="titleAlign"><option value="left">Слева</option><option value="center">По центру</option><option value="right">Справа</option></select></label><label class="card-checkbox"><input type="checkbox" name="showNumber">Показывать номер модуля</label>'+slider('numberSize','Размер номера, px')+slider('numberX','Положение номера по горизонтали, %')+slider('numberY','Положение номера по вертикали, %')+'</div><p id="card-design-status" role="status" aria-live="polite"></p><div class="card-design-actions"><button type="submit">Сохранить оформление</button><button type="button" id="reset-card-design" class="secondary">Вернуть стандартное</button></div></form></section><script type="application/json" id="card-design-seed">'+payload+'</script><script>'+(p.ROOT/'card-design.js').read_text()+'</script>'
 out=out.replace('<div class="card-design-preview-toolbar">','<p class="card-design-mobile-notice">Оформление карточек редактируется на компьютере. Текущее оформление видно в разделе «Модули».</p><div class="card-design-desktop"><div class="card-design-preview-toolbar">',1).replace('</form></section><script','</form></div></section><script',1)
 out=out.replace('<div class="card-design-desktop"><div class="card-design-preview-toolbar">','<div class="card-design-desktop"><div class="card-design-layout"><aside class="card-design-preview-pane"><div class="card-design-preview-toolbar">',1).replace('<form id="card-design-form">','</aside><form id="card-design-form">',1).replace('</form></div></section><script','</form></div></div></section><script',1)
 out=out.replace('<div class="card-design-fields">','<div class="card-design-fields"><label>Источник фона<select name="source"><option value="generated">По названию модуля</option><option value="custom">Свой фон или изображение</option></select></label><button type="button" id="generate-card-design" class="secondary">Создать по названию</button>',1)
 out=out.replace('<option value="contain">Показать изображение целиком</option>','<option value="contain">Показать изображение целиком</option><option value="stretch">Растянуть по обложке</option>',1)
 out=out.replace('<label>Высота обложки, px',slider('scale','Масштаб изображения, %')+'<label>Высота обложки, px',1)
 out=out.replace('Вернуть стандартное','Вернуть обложку по названию')
 return out

def route(env,start,active):
 import portal as p
 path=env.get('PATH_INFO','')
 if not path.startswith('/admin/module-card/'):return None
 if not can_edit(active):return p.response(start,json.dumps({'error':'Настройка оформления доступна только назначенным преподавателям'},ensure_ascii=False),'403 Forbidden',content_type='application/json')
 if env.get('REQUEST_METHOD')!='POST':return p.response(start,'','405 Method Not Allowed')
 if env.get('HTTP_SEC_CH_UA_MOBILE')=='?1' or re.search(r'iPhone|iPod|Android.*Mobile',env.get('HTTP_USER_AGENT',''),re.I):
  return p.response(start,json.dumps({'error':'Оформление карточек редактируется на компьютере'},ensure_ascii=False),'403 Forbidden',content_type='application/json')
 if env.get('HTTP_ORIGIN')!=p.ORIGIN:return p.response(start,'','403 Forbidden')
 course=path.removeprefix('/admin/module-card/')
 if not re.fullmatch('python|[a-f0-9]{16}',course) or not metadata(course):return p.response(start,'','404 Not Found')
 try:
  length=int(env.get('CONTENT_LENGTH','0'))
  if not 0<length<2500000:raise ValueError('Слишком большой запрос')
  value=json.loads(env['wsgi.input'].read(length))
  if not isinstance(value,dict):raise ValueError('Некорректный запрос')
  if value.get('reset'):
   with p.database() as db:db.execute('DELETE FROM module_card_design WHERE course=?',(course,))
   return p.response(start,json.dumps({'ok':True,'config':generated_design(metadata(course)['title'])}),content_type='application/json')
  design=clean(value.get('config'));old=get(course);design['image']=old['image']
  if value.get('removeImage') or design['source']=='generated':design['image']=''
  raw=value.get('image')
  if raw:
   binary,width,height=image_bytes(raw);design['source']='custom'
   name=hashlib.sha256(binary).hexdigest()+'.webp'
   folder=p.ROOT/'private/card-covers';folder.mkdir(mode=0o700,parents=True,exist_ok=True)
   temp=folder/(name+'.'+secrets.token_hex(4)+'.tmp');temp.write_bytes(binary);temp.replace(folder/name);design['image']=name
  with p.database() as db:db.execute('INSERT INTO module_card_design VALUES(?,?,?,?) ON CONFLICT(course) DO UPDATE SET config=excluded.config,updated=excluded.updated,editor=excluded.editor',(course,json.dumps(design,ensure_ascii=False),int(time.time()),active['login']))
  return p.response(start,json.dumps({'ok':True,'config':design},ensure_ascii=False),content_type='application/json')
 except (ValueError,TypeError,KeyError) as error:return p.response(start,json.dumps({'error':str(error)},ensure_ascii=False),'400 Bad Request',content_type='application/json')

def serve_image(env,start):
 import portal as p
 name=env.get('PATH_INFO','').removeprefix('/card-covers/')
 if env.get('REQUEST_METHOD')!='GET' or not re.fullmatch('[a-f0-9]{64}\\.webp',name):return p.response(start,'','404 Not Found')
 path=p.ROOT/'private/card-covers'/name
 if not path.is_file():return p.response(start,'','404 Not Found')
 return p.response(start,path.read_bytes(),content_type='image/webp',headers=[('Cache-Control','public, max-age=31536000, immutable')])
