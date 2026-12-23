"""Distinct lesson illustrations in the portal's amber palette."""
import base64
import hashlib
import html
import textwrap
from functools import lru_cache

@lru_cache(maxsize=128)
def poster(title, number=1):
    digest=hashlib.sha256(title.encode()).digest()
    accent=('#ffb52e','#ffc247','#ffd17a')[digest[0]%3]
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675"><defs><linearGradient id="bg"><stop stop-color="#181410"/><stop offset="1" stop-color="#49301b"/></linearGradient></defs><rect width="1200" height="675" fill="url(#bg)"/>']
    def path(d,width=8):
        parts.append(f'<path d="{d}" fill="none" stroke="{accent}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')
    def rect(x,y,w,h):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="15" fill="#241b14" stroke="{accent}" stroke-width="6"/>')
    def circle(x,y,r):
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#241b14" stroke="{accent}" stroke-width="7"/>')
    words=title.casefold()
    if 'аудит' in words:
        rect(740,130,220,300)
        for y in (190,250,310):path(f'M775 {y}h140',5)
        circle(970,360,75);path('M1025 415l70 70',17)
    elif 'приоритизац' in words:
        for i,height in enumerate((90,175,270)):rect(735+i*115,440-height,70,height)
        path('M720 480h360M752 122l100 -40 100 40',5)
    elif 'анализ' in words:
        rect(715,115,365,320)
        for i in range(4):path(f'M{765+i*80} 395v-{110+digest[i]%170}',22)
        path('M740 475h315M790 515h210',5)
    elif 'баланс' in words or 'йог' in words:
        circle(905,150,30);path('M905 190v125m-100 -75 100 45 100 -45M905 315l-115 100h230z',12)
        path('M750 460h310',5)
    elif 'персонал' in words or 'команд' in words:
        for x,y in ((790,215),(930,175),(1060,215)):
            circle(x,y,34);rect(x-43,y+55,86,125)
        path('M770 455h310M830 490h190',5)
    elif 'обратная' in words:
        rect(730,150,290,155);path('M785 305v60l65 -60')
        rect(850,355,235,120);path('M1020 475v40l-50 -40')
        path('M785 205h170m-170 45h115M890 400h135',5)
    elif 'ограничен' in words:
        path('M905 125 1090 455H720z',8);path('M905 245v100',18);circle(905,390,9)
    elif 'инструмент' in words:
        rect(740,200,330,240);rect(830,135,150,65)
        path('M740 290h330M865 275v55h80v-55',7);circle(790,370,15);circle(1020,370,15)
    elif 'ии' in words and ('внедрение' in words or 'вводная' in words):
        rect(830,225,150,150)
        for x,y in ((730,150),(1070,150),(730,450),(1070,450)):
            path(f'M{x} {y}L905 300',6);circle(x,y,28)
        path('M865 300h80m-40 -40v80',7)
    elif 'эксперимент' in words or 'гипотез' in words:
        path('M850 125h110m-90 0v135l-120 190q-15 35 25 35h280q40 0 25 -35L940 260V125',8)
        path('M805 380h200',6)
        for x,y in ((860,430),(950,415),(900,340)):circle(x,y,10)
    elif 'спринт' in words:
        path('M750 440h315M775 440V185h190l-40 60 40 60H775',8)
        circle(1020,410,40);path('M1005 410h30m-15 -15v30',5)
    else:
        for i in range(3):
            x=735+i*125;y=150+(digest[i+2]%3)*85
            rect(x,y,95,85);path(f'M{x+20} {y+42}h55',5)
            if i<2:path(f'M{x+98} {y+42}h27v{(digest[i+3]%3)*25+40}',4)
        path('M750 495h315',5)
        for i in range(5):circle(765+i*70,495,7)
    parts.append(f'<text x="64" y="104" fill="{accent}" font-family="Arial,sans-serif" font-size="27" letter-spacing="3">ВИДЕО {number:02d}</text>')
    lines=textwrap.wrap(title,width=27)
    font=42 if len(lines)<=4 else 36
    for i,line in enumerate(lines):
        parts.append(f'<text x="64" y="{225+i*(font+14)}" fill="#fff3d6" font-family="Arial,sans-serif" font-size="{font}" font-weight="600">{html.escape(line)}</text>')
    parts.append('</svg>')
    return 'data:image/svg+xml;base64,'+base64.b64encode(''.join(parts).encode()).decode()
