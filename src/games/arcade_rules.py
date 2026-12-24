"""Replay the fixed arcade rules before granting wardrobe achievements."""
DIRS=((-1,0),(0,-1),(1,0),(0,1))
LIMITS=((150,400,900),(20,50,88),(30,80,150),(200,500,800))

def replay(game,seed,events):
    if type(game)!=int or not 0<=game<4 or not isinstance(events,list) or len(events)>24000:
        raise ValueError('Некорректная партия')
    if any(type(x)!=int or not (0<=x<=5 or game==1 and 100<=x<300) for x in events):raise ValueError()
    score=0
    duration=0
    done=False
    def rand(n):
        nonlocal seed
        seed=(1664525*seed+1013904223)&0xffffffff
        return seed*n//4294967296
    if game==0:
        shapes=[[(0,0),(1,0),(2,0)],[(0,0),(0,1),(1,1)],[(0,0),(1,0),(0,1),(1,1)],[(0,0),(0,1),(1,1),(2,1),(2,0)],[(1,0),(0,1),(1,1),(2,1),(1,2)]]
        grid=set();drops=0
        x,y=3,0
        p=shapes[rand(5)].copy()
        def fits(X,Y,piece):return all(0<=X+u<9 and Y+v<15 and (X+u,Y+v) not in grid for u,v in piece)
        def fall():
            nonlocal x,y,p,score,done
            if fits(x,y+1,p):y+=1;return
            grid.update((x+u,y+v) for u,v in p)
            clear=set()
            for v in range(15):
                if all((u,v) in grid for u in range(9)):clear.update((u,v) for u in range(9))
            for u in range(0,9,3):
                for v in range(0,15,3):
                    square={(u+a,v+b) for a in range(3) for b in range(3)}
                    if square<=grid:clear.update(square)
            if clear:
                grid.difference_update(clear)
                cells=[(u,v) for u in range(9) for v in range(15) if (u,v) in grid]
                grid.clear()
                for u in range(9):
                    for j in range(sum(a==u for a,b in cells)):grid.add((u,14-j))
            score+=5+len(clear)*10
            x,y=3,0
            p=shapes[rand(5)].copy()
            done=not fits(x,y,p)
    elif game==1:
        bank=0;limit=12;opened=set();bombs=set();flags=set()
        def near(j):return [v*10+u for u in range(j%10-1,j%10+2) for v in range(j//10-1,j//10+2) if 0<=u<10 and 0<=v<10 and v*10+u!=j]
    elif game==2:
        body=[(7,8),(6,8),(5,8)];direction=2;queue=[];fruit=(11,8)
    else:
        walls=set();enemies=[];shots=[];hp=3;tick=0;cool=0
        hero=dict(x=7,y=12,d=1)
        def at(e,x,y):return e['x']==x and e['y']==y
        def base(x,y):return x==7 and y==14
        walls.update((u,v) for v in (3,6,9,12) for u in (1,2,4,5,9,10,12,13))
        walls.update((u,13) for u in (6,7,8))
        def spawn():
            for u in (1,13,7):
                if not any(at(e,u,0) for e in enemies) and not at(hero,u,0):enemies.append(dict(x=u,y=0,d=3));break
        spawn();spawn()
        def move(t,d):
            t['d']=d
            u,v=t['x']+DIRS[d][0],t['y']+DIRS[d][1]
            if not 0<=u<15 or not 0<=v<15 or (u,v) in walls or base(u,v) or at(hero,u,v) or any(at(e,u,v) for e in enemies):return False
            t.update(x=u,y=v);return True
        def hit(s):
            nonlocal hp,score,done
            u,v=s['x'],s['y']
            if not 0<=u<15 or not 0<=v<15:return True
            if (u,v) in walls:walls.remove((u,v));return True
            if base(u,v):done=not s.get('friend');return True
            if not s.get('friend') and at(hero,u,v):
                hp-=1;done=hp<=0;return True
            enemy=next((e for e in enemies if at(e,u,v)),None)
            if s.get('friend') and enemy:
                enemies.remove(enemy);score+=100;return True
            return False
    for event in events:
        if done:raise ValueError('Партия уже закончилась')
        if game==0:
            if event==5:duration+=max(140,590-2*drops);drops+=1;fall()
            elif event in (0,2):
                if fits(x+event-1,y,p):x+=event-1
            elif event==1:
                r=max(v for u,v in p);q=[(r-v,u) for u,v in p]
                for off in (0,-1,1,-2,2):
                    if fits(x+off,y,q):p=q;x+=off;break
            elif event in (3,4):
                drops+=1
                if event==4:
                    while fits(x,y+1,p):y+=1
                fall()
        elif game==1:
            if event<100:continue
            j=event%100
            if j in opened:continue
            if event>=200:
                if j in flags:flags.remove(j)
                elif len(flags)<limit:flags.add(j)
                continue
            if j in flags:continue
            if not bombs:
                candidates=[n for n in range(100) if n!=j and n not in near(j)]
                while len(bombs)<limit:bombs.add(candidates.pop(rand(len(candidates))))
            if j in bombs:done=True
            else:
                q=[j]
                while q:
                    n=q.pop()
                    if n in opened or n in flags:continue
                    opened.add(n)
                    if not any(k in bombs for k in near(n)):q.extend(near(n))
                score=bank+len(opened)
                if len(opened)==100-limit:
                    bank=score;limit=min(30,limit+1)
                    bombs.clear();flags.clear();opened.clear()
        elif game==2:
            if event!=5:
                prev=queue[-1] if queue else direction
                if event<4 and event%2!=prev%2 and len(queue)<2:queue.append(event)
                continue
            duration+=max(78,185-score//10*5)
            direction=queue.pop(0) if queue else direction
            head=tuple(v+d for v,d in zip(body[0],DIRS[direction]));eat=head==fruit
            if not all(0<=v<16 for v in head) or head in (body if eat else body[:-1]):done=True;continue
            body.insert(0,head)
            if not eat:body.pop()
            else:
                score+=10
                free=[(i%16,i//16) for i in range(256) if (i%16,i//16) not in body]
                if not free:done=True
                else:fruit=free[rand(len(free))]
        else:
            if event!=5:
                if event<4:move(hero,event)
                elif tick>=cool:shots.append(dict(hero,friend=True));cool=tick+3
                continue
            wave=score//800
            tick+=1;duration+=max(70,110-4*wave)
            kept=[]
            for shot in shots:
                if done or hit(shot):continue
                shot['x']+=DIRS[shot['d']][0];shot['y']+=DIRS[shot['d']][1]
                if not hit(shot):kept.append(shot)
            shots=kept
            if done:continue
            if score//800>wave:
                shots.clear();hp=min(3,hp+1);spawn();spawn()
                continue
            if tick%4==0:
                for e in enemies:
                    aim=(3 if e['y']<hero['y'] else 1) if e['x']==hero['x'] else (2 if e['x']<hero['x'] else 0) if e['y']==hero['y'] else 3 if e['y']<11 else 2 if e['x']<7 else 0 if e['x']>7 else 3
                    d=aim if rand(5) else rand(4)
                    if not move(e,d) or not rand(3):shots.append(e.copy())
            if tick%max(6,14-wave)==0 and len(enemies)<min(3+wave//2,6,8-score%800//100):spawn()
    return score,duration
