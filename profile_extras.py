from functools import lru_cache
import io
import time
from PIL import Image,ImageDraw
import portal as p

PRESETS={'amber':('Янтарь','#f4e3bf','#a56720'),'ocean':('Океан','#d7e8f4','#316890'),'mint':('Мята','#d8eee4','#39765e'),'violet':('Сирень','#e6dff2','#71518f'),'graphite':('Графит','#dce0e5','#485668')}

PRESETS.update({
 'robot':('Робот','#dce9ef','#426c80'),
 'cat':('Кот','#ffe4c5','#a16a38'),
 'owl':('Сова','#e8e2f1','#70598e'),
 'planet':('Планета','#dce8f8','#4775aa'),
 'book':('Книга','#dceee3','#39795a'),
 'pixel':('Пиксели','#eee0e5','#a65876')
})

VARIANTS={}
for motif in ('robot','cat','owl','planet','book','pixel'):
 for palette in ('amber','ocean','mint','violet','graphite','coral'):
  colors=PRESETS.get(palette,('Коралл','#f4dddd','#a35454'))
  key=motif+'_'+palette
  PRESETS[key]=(PRESETS[motif][0]+' · '+colors[0],colors[1],colors[2])
  VARIANTS[key]=motif

def editor(avatar):
 return '<section class="profile-card avatar-editor"><h2>Аватар</h2><div class="avatar-upload-area">'+avatar+'<div class="avatar-upload-fields"><label>Выбрать изображение<input id="avatar-file" type="file" accept="image/jpeg,image/png,image/webp"></label><p class="hint">JPG, PNG или WebP до 5 МБ.</p><button id="avatar-remove" type="button" class="secondary">Удалить аватар</button></div></div>'+choices()+'<div style="grid-column:1/-1;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:12px;text-align:center"><a href="/prompt-quiz?outfit=1" class="button">Гардероб персонажа</a><span class="hint" style="max-width:43ch">В квизах всегда виден персонаж. В профиле он появится, если нет загруженного аватара.</span></div><p id="avatar-status" role="status"></p></section>'

@lru_cache(maxsize=64)
def image(key):
    _,background,foreground=PRESETS[key]
    key=VARIANTS.get(key,key)
    canvas=Image.new('RGB',(256,256),background)
    draw=ImageDraw.Draw(canvas)
    if key=='robot':
        draw.line((128,40,128,64),fill=foreground,width=8)
        draw.ellipse((118,24,138,44),fill=foreground)
        draw.rounded_rectangle((54,64,202,210),radius=24,fill=foreground)
        for x in (94,162):draw.ellipse((x-13,100,x+13,126),fill=background)
        draw.rounded_rectangle((88,154,168,173),radius=5,fill=background)
    elif key=='cat':
        draw.polygon(((57,108),(51,39),(107,76)),fill=foreground)
        draw.polygon(((149,76),(205,39),(199,108)),fill=foreground)
        draw.ellipse((48,64,208,218),fill=foreground)
        for x in (95,161):draw.ellipse((x-10,119,x+10,139),fill=background)
        draw.polygon(((116,151),(140,151),(128,165)),fill=background)
        for y in (157,176):
            draw.line((30,y,81,y+5),fill=foreground,width=5)
            draw.line((175,y+5,226,y),fill=foreground,width=5)
    elif key=='owl':
        draw.rounded_rectangle((53,47,203,220),radius=46,fill=foreground)
        for x in (94,162):
            draw.ellipse((x-29,81,x+29,143),fill=background)
            draw.ellipse((x-10,99,x+10,123),fill=foreground)
        draw.polygon(((116,150),(140,150),(128,173)),fill=background)
        draw.line((101,190,115,201,128,190,141,201,155,190),fill=background,width=5)
    elif key=='planet':
        draw.ellipse((66,65,191,190),fill=foreground)
        draw.arc((31,90,226,174),5,175,fill=foreground,width=13)
        draw.arc((25,85,231,173),185,355,fill=foreground,width=10)
        draw.ellipse((183,44,197,58),fill=foreground)
        draw.ellipse((47,193,58,204),fill=foreground)
    elif key=='book':
        draw.polygon(((38,64),(115,78),(128,95),(141,78),(218,64),(218,200),(144,215),(128,228),(112,215),(38,200)),fill=foreground)
        draw.line((128,96,128,212),fill=background,width=6)
        for y in (107,137,167):
            draw.line((58,y,105,y+8),fill=background,width=5)
            draw.line((151,y+8,198,y),fill=background,width=5)
    elif key=='pixel':
        cells=((0,1,1,1,0),(1,0,1,0,1),(1,1,1,1,1),(0,1,0,1,0),(1,0,0,0,1))
        for y,row in enumerate(cells):
            for x,on in enumerate(row):
                if on:draw.rounded_rectangle((43+x*35,43+y*35,73+x*35,73+y*35),radius=4,fill=foreground)
    else:
        draw.ellipse((78,42,178,142),fill=foreground)
        draw.ellipse((28,151,228,345),fill=foreground)
    out=io.BytesIO();canvas.save(out,'WEBP',quality=90);return out.getvalue()

def choices():
    return '<div class="avatar-presets"><span>Готовые варианты</span><div>'+''.join('<button type="button" class="avatar-preset" data-preset="'+key+'" title="'+value[0]+'" aria-label="Аватар '+value[0]+'"><img src="/account-ui/presets/'+key+'" alt=""></button>' for key,value in PRESETS.items())+'</div></div>'

def route(env,start,who):
    path=env.get('PATH_INFO','')
    if path=='/messenger/server-avatar' and env['REQUEST_METHOD']=='GET':
        if who[0]!='staff':return p.response(start,'','403 Forbidden')
        target=p.ROOT/'robot.svg'
        return p.response(start,target.read_bytes(),content_type='image/svg+xml') if target.is_file() else p.response(start,'','404 Not Found')
    if path.startswith('/account-ui/presets/') and env['REQUEST_METHOD']=='GET':
        key=path.rsplit('/',1)[1]
        return p.response(start,image(key),content_type='image/webp') if key in PRESETS else p.response(start,'','404 Not Found')
    if path=='/account-ui/avatar/preset':
        import community
        if who[0]!='student' or env['REQUEST_METHOD']!='POST' or not community.allowed_origin(env):return community.reply(start,{'error':'Доступ запрещён.'},'403 Forbidden')
        try:
            data=community.data(env,2048);key=data.get('preset')
            if key not in PRESETS:raise ValueError()
        except (ValueError,TypeError):return community.reply(start,{'error':'Выберите аватар.'},'400 Bad Request')
        with p.database() as db:db.execute('INSERT INTO profile_avatars VALUES(?,?,?) ON CONFLICT(account) DO UPDATE SET image=excluded.image,updated=excluded.updated',(who[1],image(key),time.time_ns()))
        return community.reply(start,{'ok':True,'avatar':community.me(who)['avatar']})
    return None
