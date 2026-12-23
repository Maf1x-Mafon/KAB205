"""Небольшие векторные рисунки в системе координат 100 × 100."""
from functools import lru_cache
def ring(path,n):
    return ''.join(f'<g transform="rotate({i*360/n:g} 50 50)">{path}</g>' for i in range(n))
def path(d,c,stroke='none',w=2):
    return f'<path fill="{c}" stroke="{stroke}" stroke-width="{w}" d="{d}"/>'
def dot(x,y,r,c):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'
def oval(x,y,w,h,c):
    return f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{c}"/>'
gold,ink,red,green,pink,cream,sky='#ffbd47','#342441','#eb485b','#29936c','#ff9da9','#fff4d6','#83cff5'
def turn(body,angle,x=50,y=50):return f'<g transform="rotate({angle} {x} {y})">{body}</g>'
@lru_cache(None)
def icon(k):
    if k=='love':
        s=path('M7 34h86v56H7Z','#ffc477')+path('M7 34 50 8l43 26-43 35Z','#ff924d')
        s+=path('M50 78C39 69 12 48 16 31Q23 8 50 27Q77 7 84 31C88 47 63 69 50 78',red)+path('M24 34q2-10 13-8','none',pink,5)
        s+=path('M7 34 50 64l43-30v56H7Z',cream)+path('M7 90 50 59l43 31','#ffd180')
        s=turn(s,-9)
    elif k=='pumpkin':
        s=path('M49 40Q36 14 58 6L69 15Q51 17 58 38',green)
        s+=path('M52 24Q71 3 89 24Q64 32 52 24','#9fb552')
        for x,c in ((29,'#e76325'),(71,'#e76325'),(42,'#ff9029'),(58,'#ff9029'),(50,'#ffae36')):
            s+=oval(x,56,22,34,c)
        s+=path('M21 52 34 36 41 54ZM59 54 67 36 80 52ZM45 60l5-8 5 8ZM19 60Q25 64 32 65l2 7 8 1 1-5 15 0 2 6 7-2 1-6 14-6Q54 105 19 60',ink)
    elif k=='rocket':
        s=path('M40 69Q42 89 50 97Q59 88 61 69',gold)+path('M46 70h8l-4 19',red)
        s+=path('M37 40Q16 46 20 80L39 66M63 40Q84 46 80 80L61 66',red)
        s+=path('M50 2Q78 22 62 70H38Q22 22 50 2',cream)+path('M34 24Q39 9 50 2Q62 11 66 24',red)
        s+=dot(50,41,12,ink)+dot(50,41,9,sky)+dot(47,38,3,cream)+path('M38 65H62L61 73H39Z',ink)
        s=turn(s,33)
    elif k=='cap':
        s=path('M21 44V68Q51 92 79 68V44','#5d58ad')+path('M5 39 50 17 95 39 50 61Z','#252149','#b6aafa')
        s+=path('M50 39 88 48V70','none',gold,3)+dot(50,39,5,gold)+path('M88 65l5 14H83Z',gold)
        s=turn(s,-9)
    elif k=='fir':
        s=path('M44 70h12v25H44Z','#935547')
        for y,w,c in [(83,42,'#0b6255'),(62,33,'#0f8871'),(42,22,'#41b18a')]:
            s+=path(f'M50 {y-38}L{50+w} {y}H{50-w}Z',c)
        s+=dot(50,10,7,gold)+dot(44,37,4,red)+dot(57,53,4,cream)+dot(33,70,5,gold)+dot(65,75,4,red)
    elif k=='star':
        s=path('M50 4 64 33 96 38 73 61 78 94 50 78 22 94 27 61 4 38 36 33Z',gold,cream,2)
        s+=ring(path('M50 50 50 6 64 33Z','#fff1a2'),5)+ring(path('M50 50 36 33 50 6Z','#ed8a3f'),5)
    elif k=='flag':
        s=path('M16 91V12','none','#ac8566',6)+dot(16,9,6,gold)
        for i,c in enumerate(('#fff','#225fc8','#de414d')):
            s+=path(f'M18 {15+i*18}c30-15 45 15 73 0v19c-28 15-43-15-73 0Z',c)
    elif k=='tulips':
        s=path('M50 96 21 47M50 96 77 44M50 96V30','none',green,4)
        s+=path('M50 96Q16 88 5 56Q35 57 50 96M50 96Q60 55 95 56Q72 93 50 96','#60bf84')
        for x,y,a,c in ((23,32,-24,gold),(77,31,22,red),(50,18,0,pink)):
            s+=turn(path(f'M{x-14} {y-9}l8 6 6-10 7 10 8-6q3 30-15 32q-17-2-14-32',c)+path(f'M{x-14} {y-9}q0 32 14 32q13-4 15-32q-11 18-29 0','#cf345d70'),a,x,y)
    elif k=='book':
        s=path('M6 22H94V84Q72 77 50 87Q24 77 6 84Z','#af4655')
        s+=path('M11 16Q34 10 50 26Q67 11 89 15V75Q65 70 50 83Q34 70 11 75Z',cream)
        s+=path('M50 27V82','none','#da963f',3)+path('M65 18v36l7-6 6 5V15Z',red)
        for d in (32,43,54):s+=path(f'M20 {d}q10-2 20 4','none','#b08770',3)
        s=turn(s,-6)
    elif k=='bell':
        s=dot(50,83,10,'#a9632a')+path('M13 81C34 62 14 22 50 22C86 22 66 62 87 81Z',gold)+path('M32 59Q31 40 42 36','none',cream,6)
        s+=path('M12 82H88','none','#fa923f',7)+path('M50 19Q13-9 24 32L50 19Q87-9 76 32Z',red)+dot(50,20,7,pink)
        s=turn(s,14)
    elif k=='crystal':
        s=ring(path('M50 50V5M39 12 50 24 61 12M34 24 50 40 66 24','none','#53b7e4',5),6)+dot(50,50,10,cream)
    elif k=='sun':
        s=ring(path('M44 22Q52 19 50 2Q63 13 55 22Z','#ff9038'),12)+dot(50,50,31,gold)+dot(50,50,25,'#ffdc79')
        s+=dot(41,47,2.4,ink)+dot(59,47,2.4,ink)+path('M44 54q6 7 12 0','none','#b64936',3)
    elif k=='willow':
        s=''
        for a in [-27,3,29]:
            t=path('M50 92Q57 43 50 22','none','#9f6651',3)
            for i in range(5):
                x=46 if i%2 else 60
                t+=turn(oval(x,70-i*11,6,12,cream if i%2 else '#bfcb9a'),-35 if i%2 else 35,x,70-i*11)
            s+=turn(t+oval(50,16,6,11,cream),a,50,91)
        s+=path('M50 78Q17 54 27 89L50 78Q82 54 73 89Z',gold)
    elif k=='eggs':
        s=''
        for x,y,a,c in [(33,47,-21,red),(68,53,18,'#4baac0')]:
            t=path(f'M{x} {y-39}c23 1 42 71 0 71s-22-70 0-71',c)
            t+=path(f'M{x-21} {y}l7 6 7-6 7 6 7-6 7 6 7-6','none',cream,4)
            for j in [-1,0,1]:t+=dot(x+j*12,y-11,3,gold)+dot(x+j*12,y+16,3,gold)
            s+=turn(t,a,x,y)
    elif k=='carnation':
        s=path('M37 94 58 43M45 74Q20 63 15 50Q23 75 45 74M42 83Q74 81 77 63Z',green,green,4)
        s+=path('M58 55 31 44 59 65 77 44Z',green)
        s+='<g transform="translate(8 -16)">'+ring(path('M50 51 37 33l4-10 6 3 7-7 5 8 4-1-5 19Z','#db3444'),9)+dot(50,50,16,'#ad263e')+'</g>'
    elif k=='flame':
        s=path('M49 95Q-2 84 26 32Q26 47 38 49Q35 30 49 2Q78 24 72 52L84 39Q100 92 49 95',red)
        s+=path('M50 95Q19 80 53 41Q54 65 65 59Q78 85 50 95',gold)
    elif k=='balloons':
        s=''
        for x,y,c in ((24,40,red),(76,39,sky),(50,27,gold)):
            s+=path(f'M{x} {y+18}L50 94','none','#a4759e',2)+oval(x,y,20,24,c)+oval(x-7,y-8,4,6,cream)
    elif k=='clock':
        s=dot(50,50,42,gold)+dot(50,50,36,cream)+ring(dot(50,20,2,ink),12)+path('M50 26V50L37 29','none',ink,4)+dot(50,50,5,red)
    elif k=='smile':
        s=dot(50,50,42,gold)+dot(33,42,6,ink)+path('M60 40q8-9 15 1M28 59q21 31 44 0','none',ink,6)
    elif k=='flower':
        s=ring(oval(50,26,10,22,'#fffdfa'),10)+dot(50,50,20,gold)+dot(45,45,8,'#ffde87')
    else:raise KeyError(k)
    return '<g stroke-linejoin="round" stroke-linecap="round">'+s+'</g>'

