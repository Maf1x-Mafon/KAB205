(()=>{
'use strict';
const decks=/*DECK*/null;
const seed=window.courseSeed,linux=seed?.course==='b2604ac001000001';
const sequence=['pairs','choice','memory','judge','reverse','odd'];
const names={odd:'Лишняя пара',pairs:'Найди пару',choice:'Точный выбор',memory:'Запомни карты',judge:'Верю или нет',reverse:'Обратный ход'};
const mix=arr=>{const out=arr.slice();for(let i=out.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[out[i],out[j]]=[out[j],out[i]]}return out};
const css=`
:host{display:block;position:relative;clear:both;width:100%;margin:24px 0;min-width:0;color-scheme:dark;--bg:#181c24;--line:#3a424e;--ink:#fafafa;--dim:#b8c5d3;--sun:#ffbf43;--sea:#60e2c2;--tile:#242b36}
:host([light]){color-scheme:light;--bg:#fffaf0;--line:#dacfb9;--ink:#212732;--dim:#565e69;--sun:#a75705;--sea:#057962;--tile:#fff}
*,*::after,*::before{box-sizing:border-box}
.card,dialog{font:500 16px/1.45 system-ui,sans-serif;color:var(--ink);border:1px solid var(--line);border-radius:20px;overflow-wrap:anywhere;background:radial-gradient(ellipse at 2% -10%,#efa9361a,transparent 58%),var(--bg)}
.card{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:clamp(15px,3vw,25px)}
svg{width:53px;height:53px;color:var(--sun);flex:none}
.copy{flex:1 1 190px;min-width:0}.tag{color:var(--sun);font-weight:750;font-size:12px;letter-spacing:1.35px;text-transform:uppercase}
h2,h3,p{margin:0}h3{font-size:clamp(18px,2.1vw,23px);line-height:1.22;margin:5px 0}p,.muted{color:var(--dim);font-size:14px}
button{color:var(--ink);cursor:pointer;font:650 16px/1.3 system-ui;border:1px solid var(--line);background:var(--tile);border-radius:12px;min-height:44px;padding:10px 15px;overflow-wrap:anywhere;touch-action:manipulation;transition:border-color .15s,background .15s}
button:focus-visible{outline:3px solid var(--sea);outline-offset:2px}
.primary{background:#ffbb35;color:#221708;border-color:#ffc85a;padding:12px 21px}
@media(hover:hover){button:hover:enabled{border-color:var(--sun)}.primary:hover{background:#ffcd68}}
dialog{width:min(670px,calc(100vw - 20px));max-width:100%;max-height:calc(100dvh - 20px);padding:clamp(14px,3vw,26px);margin:auto;box-shadow:0 16px 75px #0005;overscroll-behavior:contain}
dialog::backdrop{background:#060a13ce}
.top,.row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.top b{flex:1;min-width:95px;font-size:17px}
.top button{padding:7px 12px;font-size:14px}.top .close{font-size:22px;line-height:1;width:44px}
.row{margin:18px 0 8px;font-size:14px;font-variant-numeric:tabular-nums}
.track{display:flex;gap:5px;margin-bottom:22px}.track i{height:5px;background:var(--line);flex:1;border-radius:4px;overflow:hidden}.track i:after{display:block;content:'';background:var(--sun);width:var(--filled,0%);height:100%}
h2{font-size:clamp(21px,4vw,27px);line-height:1.22;margin:10px 0 6px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:17px 0 0}.column{display:grid;grid-template-rows:repeat(4,1fr);gap:8px}
.grid button{width:100%;min-height:64px;padding:12px;white-space:normal;word-break:normal}
.prompt{margin:18px 0 0;text-align:center;padding:clamp(16px,4vw,35px) 12px;border:1px solid var(--line);background:var(--tile);border-radius:16px;font-size:clamp(20px,4vw,28px);font-weight:700}
.feedback{min-height:45px;padding:12px 0 0;font-size:15px;color:var(--sea);font-weight:600}.wrong{color:#ff9797}:host([light]) .wrong{color:#a72922}
button[aria-pressed=true]{border-color:var(--sun);color:var(--sun);background:#ffa5251c}
button.hit{background:#19bd921f;border-color:var(--sea);color:var(--sea)}
button.miss{background:#cb493422;border-color:#e66a5e}
.cardback{font-size:23px;background:repeating-linear-gradient(45deg,transparent 0 8px,#758aa314 8px 11px),var(--tile);color:var(--sun)}
.end{padding:19px 0;text-align:center}.end strong{display:block;font-size:42px;color:var(--sun);margin:14px 0}.end button{margin:16px 4px 0}
@media(max-width:540px){.card .primary{flex:1 1 100%}.grid,.column{gap:6px}.grid button{font-size:14px;padding:8px 6px;min-height:58px}.top{gap:6px}.top b{font-size:14px}.row{margin-top:12px;gap:5px;font-size:13px}.track{margin-bottom:13px}.top button{padding:7px 9px}svg{width:40px;height:40px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
`;
const host=document.createElement('div');host.className='block-game';
const root=host.attachShadow({mode:'open'});
root.innerHTML=`<style>`+css+`</style><section class="card">
<svg viewBox="0 0 56 56" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
<path d="M20 15h16c8 0 10 5 12 13l3 11c1.6 8-5 10-10 5l-6-7H21l-6 7c-5 5-11.6 3-10-5l3-11c2-8 4-13 12-13Z" fill="#ffb63914"/><path d="M13 26h10m-5-5v10"/><circle cx="36" cy="28" r="2" fill="var(--sea)" stroke="none"/><circle cx="41" cy="23" r="2" fill="currentColor" stroke="none"/><path d="m29 4 1.3 3.2L34 8.5l-3.7 1.3L29 13l-1.3-3.2L24 8.5l3.7-1.3z" fill="var(--sea)" stroke="none"/></svg>
<div class="copy"><div class="tag">Мини-игра · 5 мин 30 с</div><h3></h3><p class="teaser"></p></div><button class="primary start" type="button">Играть →</button></section>
<dialog aria-labelledby="game-title"><div class="top"><b id="game-title"></b><button class="pause" type="button">Пауза</button><button type="button" class="close" aria-label="Закрыть игру">×</button></div>
<div class="row"><span class="round"></span><b class="time" role="timer"></b><b class="score"></b></div>
<div class="track" aria-hidden="true"></div><div class="stage"></div><div role="status" class="feedback"></div></dialog>`;
const $=s=>root.querySelector(s),dlg=$('dialog'),stage=$('.stage'),feed=$('.feedback');
const el=(tag,parent,text,cls='')=>{const x=document.createElement(tag);x.className=cls;x.textContent=text;parent.append(x);return x};
const btn=(parent,text,fn,cls='')=>{const x=el('button',parent,text,cls);x.type='button';x.onclick=()=>{if(!paused&&!lock&&!finished)fn(x)};return x};
let block=-1,deck,offset=0,phase,elapsed,last,score,streak,total,correct,paused,finished,lock,interval,wait,bag,mode;
const bars=Array.from({length:6},()=>el('i',$('.track'),''));
function clearWait(){clearTimeout(wait);lock=false}
function later(ms,fn){lock=true;wait=setTimeout(()=>{lock=false;if(dlg.open&&!finished){if(paused)pendingResume=fn;else fn()}},ms)}
function result(ok,text){
 total++;if(ok){correct++;streak++;score+=10+Math.min(streak-1,5)*2}else streak=0;
 $('.score').textContent=score+' очков';
 feed.className='feedback'+(ok?'':' wrong');
 feed.textContent=ok?(streak>1?'Верно! Серия ×'+streak:'Верно!'):text;
}
function paint(){
 clearWait();stage.replaceChildren();feed.textContent='';
 mode=sequence[(phase+offset)%sequence.length];
 el('h2',stage,names[mode]);
 const tip=el('p',stage,'');
 if(mode==='pairs'||mode==='memory'){
  const memory=mode==='memory';
  tip.textContent=memory?'Откройте две карточки. Найдите термин и его значение.':'Выберите термин слева и его значение справа.';
  const group=mix(deck).slice(0,4),grid=el('div',stage,'','grid');
  let selected=null,left=4;
  function tile(parent,pair,i,pos){
   const b=btn(parent,memory?'?':pair[i],()=>{
    if(selected?.b===b){if(!memory){b.setAttribute('aria-pressed','false');selected=null}return}
    if(memory){b.textContent=pair[i];b.classList.remove('cardback');b.removeAttribute('aria-label')}
    if(!memory&&selected?.i===i){selected.b.setAttribute('aria-pressed','false');selected=null}
    if(!selected){selected={b,pair,i,pos};b.setAttribute('aria-pressed','true');return}
    const first=selected;selected=null;
    const ok=first.pair===pair;
    result(ok,memory?'Запомните позиции и попробуйте ещё.':'Эти карточки не подходят друг другу.');
    for(const x of [b,first.b]){x.setAttribute('aria-pressed','false');x.classList.add(ok?'hit':'miss');if(ok)x.disabled=true}
    if(ok){if(!--left)later(790,paint);return}
    later(940,()=>{for(const [x,n] of [[b,pos],[first.b,first.pos]]){
     x.classList.remove('miss');if(memory){x.classList.add('cardback');x.textContent='?';x.setAttribute('aria-label','Карта '+(n+1))}
    }});
   },memory?'cardback':'');
   if(memory)b.setAttribute('aria-label','Карта '+(pos+1));
  }
  if(memory)mix(group.flatMap(pair=>[[pair,0],[pair,1]])).forEach(([p,i],j)=>tile(grid,p,i,j));
  else for(const i of [0,1]){const col=el('div',grid,'','column');mix(group).forEach((p,j)=>tile(col,p,i,j))}
 }else if(mode==='odd'){
  tip.textContent='У трёх карточек описание верное. Найдите одну ошибку.';
  const group=mix(deck),wrong=group[0],grid=el('div',stage,'','grid');
  for(const pair of mix(group.slice(0,4))){
   const label=pair[0]+' — '+(pair===wrong?group[4]:pair)[1];
   const button=btn(grid,label,b=>{
    const ok=pair===wrong;
    result(ok,'Исправление — '+wrong.join(' · '));
    if(ok)feed.textContent+=' Правильная пара — '+wrong.join(' · ');
    for(const x of grid.children){if(x.dataset.odd==='1')x.classList.add('hit');else if(x===b)x.classList.add('miss')}
    later(2100,paint);
   });
   if(pair===wrong)button.dataset.odd='1';
  }
 }else{
  if(!bag.length)bag=mix(deck);
  const pair=bag.pop(),others=mix(deck.filter(x=>x!==pair)).slice(0,3);
  const judge=mode==='judge',side=mode==='reverse'?1:0;
  tip.textContent=judge?'Подходит ли описание к карточке?':side?'Найдите понятие по описанию.':'Выберите подходящее значение.';
  const yes=Math.random()<.5;
  el('div',stage,judge?pair[0]+' — '+(yes?pair:others[0])[1]:pair[side],'prompt');
  const grid=el('div',stage,'','grid');
  const choices=judge?['Верно','Неверно']:mix([pair,...others]).map(p=>p[1-side]);
  const answer=judge?choices[yes?0:1]:pair[1-side];
  for(const choice of choices)btn(grid,choice,b=>{
   const ok=choice===answer;
   result(ok,'Верная пара — '+pair.join(' · '));
   for(const x of grid.children){if(x.textContent===answer)x.classList.add('hit');else if(x===b)x.classList.add('miss')}
   later(ok?760:2100,paint);
  });
 }
}
function stop(){clearInterval(interval);clearWait()}
function end(){
 stop();finished=true;$('.pause').hidden=true;stage.replaceChildren();feed.textContent='';
 const box=el('div',stage,'','end');el('h2',box,'Финиш!');el('strong',box,score+' очков');
 el('p',box,total?'Верных ответов — '+correct+' из '+total+'. Точность — '+Math.round(correct/total*100)+' %.':'Попробуйте ещё раз в своём темпе.');
 el('button',box,'Сыграть ещё','primary').onclick=start;
 el('button',box,'К уроку').onclick=()=>dlg.close();
}
function tick(){
 if(paused||finished||!dlg.open)return;
 const t=performance.now();elapsed=Math.min(330000,elapsed+(t-last));last=t;
 let n=Math.min(5,Math.floor(elapsed/55000));
 if(n!==phase){phase=n;bag=[];paint();dlg.scrollTop=0}
 const sec=Math.ceil((330000-elapsed)/1000);
 $('.time').textContent=Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0');
 $('.round').textContent='Раунд '+(phase+1)+'/6 · '+Math.ceil((55000*(phase+1)-elapsed)/1000)+' с';
 bars.forEach((v,i)=>v.style.setProperty('--filled',Math.max(0,Math.min(100,(elapsed-i*55000)/550))+'%'));
 if(elapsed>=330000)end();
}
function start(){
 stop();paused=finished=false;phase=-1;score=total=streak=correct=elapsed=0;
 $('.score').textContent='0 очков';$('.pause').hidden=false;$('.pause').textContent='Пауза';
 if(!dlg.open)dlg.showModal();
 last=performance.now();tick();interval=setInterval(tick,250);
}
function pause(){
 if(finished||!dlg.open)return;
 if(paused){paused=false;last=performance.now();$('.pause').textContent='Пауза';stage.replaceChildren(...suspended);suspended=[];if(pendingResume){const fn=pendingResume;pendingResume=null;fn()}return}
 tick();if(finished)return;
 paused=true;$('.pause').textContent='Продолжить';feed.textContent='';
 suspended=[...stage.children];stage.replaceChildren();el('h2',stage,'Пауза');el('p',stage,'Время остановлено. Вернитесь, когда будете готовы.');
}
let suspended=[],pendingResume=null;
$('.pause').onclick=pause;$('.close').onclick=()=>dlg.close();
dlg.onclose=()=>{stop();suspended=[];pendingResume=null};
$('.start').onclick=start;
root.addEventListener('keydown',ev=>{ev.stopPropagation();if(ev.key==='Escape'&&dlg.open)dlg.close()});
root.addEventListener('click',ev=>ev.stopPropagation());
document.addEventListener('visibilitychange',()=>{if(document.hidden&&dlg.open&&!paused)pause()});
function place(){
 host.toggleAttribute('light',document.documentElement.dataset.theme==='light');
 let target,index;
 if(linux){
  const id=document.querySelector('nav [aria-current=page][data-lesson-hash]')?.dataset.lessonHash;
  index=Number(id?.slice(8));
  if(decks[index])target=index%2?[...document.querySelectorAll('#op-supplement .op-actions')].find(x=>x.getClientRects().length):document.querySelector('#next')?.parentElement;
 }else{
  for(const key of Object.keys(decks)){
   const page=document.getElementById('lesson-'+key);
   if(!page||page.hidden||!page.getClientRects().length)continue;
   index=Number(key);target=page.querySelector('.lesson-footer,.lesson-end')||page.querySelector('.lesson-complete')?.parentElement;
   if(!target)target=[...page.querySelectorAll('p')].reverse().find(p=>p.querySelector(':scope > button'));
   break;
  }
 }
 if(!target||!target.getClientRects().length){
  if(host.isConnected){if(dlg.open)dlg.close();host.remove()}return;
 }
 if(index!==block||!host.isConnected){
  if(dlg.open)dlg.close();block=index;
  const [title,...pairs]=decks[index];deck=pairs;
  offset=(Object.keys(decks).indexOf(String(index))+Object.keys(decks).length)%5;
  if(window.courseSeed?.course)offset=(offset+Number.parseInt(seed.course.slice(-2),16))%5;
  $('h3').textContent=title;$('#game-title').textContent=title;
  $('.teaser').textContent=names[sequence[offset]]+' и ещё 5 раундов. Без оценки.';
  target.before(host);
 }
}
let scheduled=false;
function refresh(){if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;place()})}}
function bind(){
 new MutationObserver(refresh).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['aria-current','hidden','data-supplement']});
 new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
 window.addEventListener('hashchange',refresh);window.addEventListener('pageshow',refresh);refresh();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',bind,{once:true});else bind();
})();