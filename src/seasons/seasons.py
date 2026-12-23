"""Оформление выбирается на сервере по календарю Москвы."""
import json
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
import portal as p
import festival_art as art

# Название, рисунок, цвет ночного неба, цвет бумаги, акцент
THEMES={
'winter':('Новый год','fir','123753','dcf4ff','ffd479'),
'christmas':('Рождество','star','252359','ede6ff','f4bc5b'),
'oldyear':('Старый Новый год','clock','143e45','daf4ef','ffa665'),
'water':('Крещение','crystal','123a68','d6f4ff','68c6ff'),
'students':('День студента','cap','392c67','efe8ff','be94ff'),
'love':('День святого Валентина','love','511f42','ffe2ea','ff718d'),
'defender':('День защитника Отечества','star','203c47','ddede8','ed795e'),
'mar8':('8 Марта','tulips','5a2649','ffe8f1','ff8da9'),
'mas':('Масленица','sun','68321d','ffedca','ffaf32'),
'equinox':('Весеннее равноденствие','flower','144742','dcf6e9','fbba4b'),
'laugh':('День смеха','smile','3e285d','f5e2ff','ff985c'),
'space':('День космонавтики','rocket','162151','dce8ff','77b4fa'),
'willow':('Вербное воскресенье','willow','254e44','e7f4d8','abc96b'),
'easter':('Пасха','eggs','502451','f9e4fa','f9939e'),
'may':('Праздник Весны и Труда','flower','114753','def5ed','ff996f'),
'victory':('День Победы','carnation','3e2027','faede1','dc5945'),
'letters':('День славянской письменности и культуры','book','383053','f8edd5','efb05d'),
'bell':('Последний звонок','bell','262e61','e9e8ff','ffc952'),
'children':('День защиты детей','balloons','173d62','dcf3ff','66c8ee'),
'russia':('День России','flag','113765','deedff','e75162'),
'trinity':('Троица','willow','22462e','e7f5cf','98c96b'),
'kupala':('Иван Купала','flame','133c42','dcf2e4','ff9356'),
'family':('День семьи, любви и верности','flower','225246','f0f7d0','ffc759'),
'knowledge':('День знаний','book','4e2e21','ffebcf','ee935b'),
'teacher':('День учителя','cap','40305c','ffebda','ffa456'),
'halloween':('Хеллоуин','pumpkin','291c4b','eee4ff','ff903c'),
'unity':('День народного единства','flag','132e56','e4edff','ee6877'),
}
def today():return datetime.now(ZoneInfo('Europe/Moscow')).date()

def easter(y):
    a,b,c=y%4,y%7,y%19
    d=(19*c+15)%30
    e=(2*a+4*b-d+34)%7
    return date(y,3,22)+timedelta(days=d+e+y//100-y//400-2)

def love_day(day):return day.month==2 and 10<=day.day<=14

def holiday(day):
    m,d=day.month,day.day
    if m==12:return 'winter'
    if m==1:
        if 6<=d<=8:return 'christmas'
        if d in (13,14):return 'oldyear'
        if d in (18,19):return 'water'
        if d in (24,25):return 'students'
        return 'winter'
    if love_day(day):return 'love'
    if m==2 and 21<=d<=23:return 'defender'
    if (m,d)==(3,8):return 'mar8'
    delta=(day-easter(day.year)).days
    if -55<=delta<=-49:return 'mas'
    if delta==0:return 'easter'
    if (m,d)==(5,9):return 'victory'
    if delta==-7:return 'willow'
    if delta==49:return 'trinity'
    for month,a,b,key in ((3,6,7,'mar8'),(3,20,21,'equinox'),(4,1,1,'laugh'),
        (4,10,12,'space'),(5,1,1,'may'),(5,7,9,'victory'),(5,24,24,'letters'),
        (5,25,25,'bell'),(6,1,1,'children'),(6,12,12,'russia'),(7,6,7,'kupala'),
        (7,8,8,'family'),(9,1,1,'knowledge'),(10,5,5,'teacher'),(10,29,31,'halloween'),
        (11,4,4,'unity')):
        if m==month and a<=d<=b:return key
    if delta==1:return 'easter'
    return ''

def current(cfg):
    mode=cfg['mode']
    if mode=='on':return 'winter'
    if mode=='calendar':return holiday(today())
    if mode.startswith('festival:') and mode[9:] in THEMES:return mode[9:]
    return ''

def schedule(day):
    from itertools import groupby
    output=[]
    for key,dates in groupby((day+timedelta(days=i) for i in range(366)),holiday):
        if not key:continue
        r=list(dates)
        text=r[0].strftime('%d.%m')+('–'+r[-1].strftime('%d.%m') if len(r)>1 else '')
        output.append('<li><time>'+text+'</time><span>'+THEMES[key][0]+'</span></li>')
    return ''.join(output)

def settings_ui(cfg):
    day=today()
    active=current(cfg)
    chosen=active or holiday(day) or 'winter'
    choices=''.join('<option value="'+key+'"'+(' selected' if chosen==key else '')+'>'+row[0]+'</option>' for key,row in THEMES.items())
    data={key:[*row,art.icon(row[1])] for key,row in THEMES.items()}
    return ((p.ROOT/'festival-settings.html').read_text().replace('<!--options-->',choices)
        .replace('<!--schedule-->',schedule(day)).replace('__TODAY__',day.strftime('%d.%m.%Y'))
        .replace('__AUTO__',json.dumps(holiday(day))).replace('__DESIGNS__',json.dumps(data,ensure_ascii=False)))

def tokens(content,key):
    name,design,night,paper,accent=THEMES[key]
    return (content.replace('__FEST__',key).replace('__NAME__',name).replace('__NIGHT__','#'+night)
        .replace('__PAPER__','#'+paper).replace('__ACCENT__','#'+accent).replace('__ICON__',art.icon(design)))

def entry(head,form,title,key,cfg):
    hero=tokens((p.ROOT/'festival-login.html').read_text(),key)
    return head.replace('<main class="auth">','<main class="auth festival-entry">')+hero.replace('<!--title-->',title).replace('__MOVE__',str(int(cfg['animation'])))+form

def decor(key,module,cards,cfg):
    content=tokens((p.ROOT/'festival-strip.html').read_text(),key)
    return content.replace('__FEST_CONFIG__',json.dumps(dict(module=module,cards=cards,animation=cfg['animation'])))

