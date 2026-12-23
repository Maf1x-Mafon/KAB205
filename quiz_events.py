"""Group invitations on the dashboard. Joining always needs an authenticated POST."""
from html import escape
import time
import portal as p


def events(db,account,now):
    return [dict(id=row['id'],title=row['title'],minutes=row['minutes'],total=row['total'],
                 status='running' if row['started'] is not None else 'waiting',
                 ends=row['ends'],joined=row['joined'] is not None,submitted=row['submitted'] is not None)
            for row in db.execute("""SELECT r.id,r.title,r.minutes,r.total,r.started,r.ends,e.joined,e.submitted
                FROM accounts a JOIN roster s ON s.id=a.roster_id
                JOIN prompt_rooms r ON r.closed IS NULL AND (r.ends IS NULL OR r.ends>?)
                LEFT JOIN prompt_entries e ON e.room=r.id AND e.account=a.id
                WHERE a.id=? AND ((r.audience<>'' AND r.audience=s.group_code) OR e.account IS NOT NULL)
                ORDER BY (e.account IS NOT NULL) DESC,r.created DESC,r.id DESC""",(now,account))]


def card(event):
    running=event['status']=='running'
    joined=event['joined']
    title=escape(event['title'])
    if event['submitted']:
        state='Ответы отправлены'
        action='Открыть квиз'
    elif running:
        state='Квиз идёт' if joined else 'Квиз уже начался. Вход закрыт'
        action='Продолжить' if joined else ''
    else:
        state='Вы в лобби' if joined else 'Вход без кода'
        action='Вернуться в лобби' if joined else 'Подключиться'
    link=(f'<a class="button" href="/prompt-quiz?event={event["id"]}">{action}'
          '<span aria-hidden="true"> →</span></a>') if action else ''
    return f"""<article class="quiz-event" data-event-id="{event['id']}">
     <div class="qe-icon" aria-hidden="true"><svg viewBox="0 0 64 64" fill="none" width="62" height="62">
      <path d="M29 10h18a6 6 0 0 1 6 6v30a6 6 0 0 1-6 6H29a6 6 0 0 1-6-6V16a6 6 0 0 1 6-6" transform="rotate(12 38 31)" fill="#ffd69b"/>
      <g transform="rotate(-9 27 33)"><rect x="10" y="11" width="35" height="44" rx="7" fill="#fffaf0" stroke="#915218" stroke-width="2"/>
      <path d="M20.5 27a7 7 0 1 1 10 6c-3 1.5-3.5 3-3.5 4.5" stroke="#8e4514" stroke-width="4" stroke-linecap="round"/>
      <circle cx="27" cy="44" r="2.5" fill="#8e4514"/></g><path d="m49 8 2 5 5 2-5 2-2 5-2-5-5-2 5-2z" fill="#fff"/></svg></div>
     <div class="qe-content"><div class="qe-label">Временное событие</div>
      <h2>{title}</h2><p>Вопросов — {event['total']} · {event['minutes']} мин · {state}</p></div>
      {link}</article>"""


def cards(account):
    with p.database() as db:
        return ''.join(map(card,events(db,account,int(time.time()))))


def inject(body,account):
    anchor='<div class="cards">'
    if anchor not in body:return body
    return body.replace(anchor,STYLE+anchor+cards(account),1).replace('</main>',WATCH+'</main>',1)


STYLE="""<style>
.student-dashboard .cards>.quiz-event{grid-column:1/-1;display:flex;gap:20px;align-items:center;min-width:0;
 padding:24px 26px;border-radius:22px;margin:0;background:linear-gradient(112deg,#fff0cf,#fffbf4);
 border:1px solid #e7b657;color:#312717;box-shadow:0 4px 16px #49280008}
.quiz-event .qe-icon{display:grid;place-items:center;flex:none;border-radius:22px;width:78px;height:78px;
 background:linear-gradient(135deg,#e7672e,#ffb324);box-shadow:inset 0 1px 0 #ffffff52}
.quiz-event .qe-content{flex:1;min-width:0;overflow-wrap:anywhere}
.quiz-event .qe-label{font-size:.8rem;letter-spacing:.09em;text-transform:uppercase;font-weight:750;color:#8a4707}
.student-dashboard .quiz-event h2{font-size:clamp(20px,2vw,26px);line-height:1.22;color:inherit;margin:7px 0}
.student-dashboard .quiz-event p{font-size:16px;line-height:1.45;margin:0;color:inherit}
html[data-theme] .student-dashboard .quiz-event a.button{flex:none;display:inline-flex;gap:10px;justify-content:center;
 align-items:center;min-height:48px;padding:12px 20px!important;border-radius:14px;margin:0;width:auto!important;
 color:#241802!important;background:#ffb52c!important;text-decoration:none;white-space:normal}
html[data-theme] .student-dashboard .quiz-event a.button:hover{background:#ffc654!important}
html[data-theme=dark] .student-dashboard .cards>.quiz-event{background:linear-gradient(110deg,#392b1a,#242424);color:#fff2da;border-color:#94642f}
html[data-theme=dark] .quiz-event .qe-label{color:#ffc76b}
@media(max-width:760px){.student-dashboard .cards>.quiz-event{padding:18px;gap:16px;flex-wrap:wrap}
.quiz-event .qe-icon{width:48px;height:52px;border-radius:14px;align-self:flex-start}
.quiz-event .qe-icon svg{width:44px;height:44px}
html[data-theme] .student-dashboard .quiz-event a.button{flex-basis:100%;max-width:100%;box-sizing:border-box}
.student-dashboard .quiz-event p{font-size:14px}.quiz-event .qe-label{font-size:12px;letter-spacing:.045em}}
</style>"""

# Return only server templates with escaped titles. Never embed a join code or teacher data.
WATCH="""<script>
(()=>{
 const grid=document.querySelector('.student-dashboard .cards');
 if(!grid)return;
 let last=null,busy=false;
 async function update(){
  if(busy||document.hidden)return;
  busy=true;
  try{
   const res=await fetch('/prompt-quiz/events',{cache:'no-store',redirect:'error'});
   if(!res.ok)return;
   const {html}=await res.json();
   if(typeof html!=='string'||last===html||document.activeElement?.closest('.quiz-event'))return;
   grid.querySelectorAll(':scope > .quiz-event').forEach(x=>x.remove());
   grid.insertAdjacentHTML('afterbegin',html);
   last=html
  }catch{}finally{busy=false}
 }
 setInterval(update,12000);
 document.addEventListener('visibilitychange',update);
 addEventListener('pageshow',e=>{if(e.persisted)update()})
})();
</script>"""
