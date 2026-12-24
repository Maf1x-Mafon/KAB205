"""Exercise account-bound rewards without using production accounts or files."""
from social_test import *
import social_test as test
import arcade_rules as rules
from quiz_format import Invalid

path='/account-ui/arcade/result'
req(path,dict(action='start',game=2),403)
st(dict(action='start',game=9),path,400)
run=st(dict(action='start',game=1),path)
test.token=other
st(dict(action='finish',token=run['token'],events=[]),path,409)
test.token=main
st(dict(action='finish',token=run['token'],events=[False]),path,400)
with p.database() as db:
    look=quiz_cast.current(db,1)
    look.update(top=66,pants=13,shoes=14,hat=10)
    try:quiz_cast.save(db,1,look,int(time.time()))
    except Invalid:pass
    else:raise AssertionError('Locked items accepted')
seed=run['seed'];bombs=set()
near=lambda j:[v*10+u for u in range(j%10-1,j%10+2) for v in range(j//10-1,j//10+2) if 0<=u<10 and 0<=v<10 and v*10+u!=j]
candidates=[n for n in range(100) if n!=0 and n not in near(0)]
while len(bombs)<12:
    seed=(1664525*seed+1013904223)&0xffffffff
    bombs.add(candidates.pop(seed*len(candidates)//4294967296))
events=[]
for j in range(100):
    if j in bombs:continue
    events.append(100+j)
    score,_=rules.replay(1,run['seed'],events)
    if score==88:break
result=st(dict(action='finish',token=run['token'],events=events),path)
assert result['score']==88 and result['unlocked']==[1,2,3],result
assert not st(dict(action='finish',token=run['token'],events=events),path)['unlocked']
with p.database() as db:
    assert {603,604,605}<=set(quiz_cast.unlocked(db,1))
    assert 603 not in quiz_cast.unlocked(db,2)
    quiz_cast.save(db,1,look,int(time.time()))
with p.database() as db:assert quiz_cast.current(db,1)['top']==66
print('Arcade rewards PASS',flush=True)
