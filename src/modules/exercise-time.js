(()=>{
'use strict';
const seed=window.courseSeed,review=!!(window.__COURSE_REVIEW__||window.__EXERCISE_TIME_REVIEW__||seed?.review),own=!!(window.__COURSE_ADMIN_PREVIEW__||seed?.adminOwn);
const course=seed?.course||'python',panels=new Map(),pending=new Map();
let state={timers:window.__EXERCISE_TIMES__||seed?.exerciseTimes||{},revision:0,account_id:null},ready=review||own,offset=0;
const style=document.createElement('style');style.textContent='.exercise-time{display:block;margin:8px 0;font:14px/1.5 system-ui;color:inherit;opacity:.85;overflow-wrap:anywhere}.exercise-time[hidden]{display:none!important}';style.textContent+='.review-time{grid-column:1/-1;flex:0 0 100%;width:100%;min-width:0;box-sizing:border-box;font-variant-numeric:tabular-nums;white-space:normal;pointer-events:none}.exercise-time.review-time{pointer-events:auto;line-height:1.55}';document.head.append(style);
// Read-only teacher view. Elapsed time uses the server clock, not the device clock.
if((seed?.review || (!seed && window.__EXERCISE_TIME_REVIEW__ && !window.__COURSE_COMPLETED__)) && !own){
 const origin=Number(seed?.reviewNow??window.__EXERCISE_NOW__), at=performance.now();
 const stamp=new Intl.DateTimeFormat('ru-RU',{timeZone:'Europe/Moscow',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
 const mounted=new Map();
 function since(ms){
  const secs=Math.max(0,Math.floor(ms/1000)),mins=Math.floor(secs/60),hours=Math.floor(mins/60);
  if(secs<60)return secs+' сек.';
  if(mins<60)return mins+' мин. '+secs%60+' сек.';
  if(hours<24)return hours+' ч '+mins%60+' мин.';
  return Math.floor(hours/24)+' дн. '+hours%24+' ч';
 }
 function paint(label,keys){
  const times=keys.map(k=>state.timers?.[k]).filter(x=>Number.isSafeInteger(x?.last_edit)&&x.last_edit>0);
  const t=times.sort((a,b)=>b.last_edit-a.last_edit)[0];
  const text=t?'Последнее изменение · '+stamp.format(t.last_edit)+' МСК'+(Number.isFinite(origin)?' · '+since(origin+performance.now()-at-t.last_edit)+' назад':''):'Время изменения не зафиксировано';
  if(label.textContent!==text)label.textContent=text;
  if(t && label.getAttribute('datetime')!==new Date(t.last_edit).toISOString()){
   label.dateTime=new Date(t.last_edit).toISOString();
   label.title='От первой правки до последней · '+duration(t.last_edit-t.started);
  }else if(!t){label.removeAttribute('datetime');label.removeAttribute('title')}
 }
 function place(box,...keys){
  if(!box||!keys.length)return;
  let item=mounted.get(box);
  if(!item||item.label.parentElement!==box){
   const label=document.createElement('time');label.className='exercise-time review-time';
   const before=box.querySelector(':scope > .review-execution,:scope > .trial-actions,:scope > .shell');
   box.insertBefore(label,before);
   mounted.set(box,item={label});
  }
  item.keys=keys;item.label.dataset.exercise=keys[0];
  paint(item.label,keys);
 }
 function extra(){
  for(const [box] of mounted)if(!box.isConnected)mounted.delete(box);
  document.querySelectorAll('[data-review-time]').forEach(box=>place(box,box.dataset.reviewTime));
  document.querySelectorAll('[data-question^="original-lesson-"]').forEach(box=>{
   const m=box.dataset.question.match(/^original-lesson-(\d+)-(.+)$/);
   if(m)place(box,(Number(m[1])-1)+'-native-'+m[2]);
  });
 }
 if(!seed){
  document.querySelectorAll('.practice-editor[data-editor-key]').forEach(el=>place(el,el.dataset.editorKey));
  document.querySelectorAll('.self-check,.offline-quiz').forEach((el,i)=>{
   const n=el.closest('.lesson-page')?.id.match(/^lesson-(\d+)$/)?.[1];
   if(n!==undefined)place(el,n+'-q'+i);
  });
 }else{
  document.querySelectorAll('article[id^="lesson-"]').forEach(a=>{
   const prefix=a.id.slice(7)+'-work-';
   a.querySelectorAll('.multi-quiz[id]').forEach(form=>place(form,prefix+form.id));
   a.querySelectorAll('form.pd-pairs,#deployment-match').forEach(form=>{
    const base=prefix+(form.id==='deployment-match'?'deployment.':'');
    place(form,...Array.from(form.querySelectorAll('select[name]'),e=>base+e.name));
   });
   a.querySelectorAll('textarea:not(.lab-code)').forEach(e=>{
    if(!e.closest('.pandas-lab,#trial,.practice-editor')&&!window.aiLlmModule)place(e.closest('.project-work')||e.parentElement,prefix+(e.id==='project-feedback'?'feedback':'draft'),...(e.closest('.project-work')?[prefix+'project-link']:[]));
   });
  });
  extra();
  if(window.aiLlmModule||document.querySelector('#trial,.pandas-lab')){
   new MutationObserver(list=>{
    if(list.some(x=>x.type==='attributes'||[...x.addedNodes].some(n=>n.nodeType===1&&(n.matches('[data-review-time],[data-question]')||n.querySelector('[data-review-time],[data-question]')))))extra();
   }).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['data-review-time']});
  }
 }
 function update(){
  if(document.hidden)return;
  for(const {label,keys}of mounted.values())if(label.getClientRects().length)paint(label,keys);
 }
 setInterval(update,1000);document.addEventListener('visibilitychange',update);
 return;
}

// Start on first opening of the current practical lesson, not every visit.
function practiceClock(){
 if(review||own||seed?.readOnly||seed?.completedReview||window.__COURSE_COMPLETED__)return;
 const linux=document.querySelector('#op-supplement')&&document.querySelector('#next');
 const entries=[];
 if(linux){
  document.querySelectorAll('article.lesson-page').forEach((page,i)=>entries.push({page,i:2*i,btn:linux}));
 }else{
  document.querySelectorAll('.lesson-page').forEach(page=>{
   const editors=[...page.querySelectorAll('.practice-editor .solution-code')];
   const lab=page.querySelector('.pandas-lab .lab-code');
   const project=page.querySelector('.project-work textarea')||page.querySelector('textarea:not(.lab-code,.solution-code,.python-stdin)');
   const btn=page.querySelector('.lesson-complete,.lesson-footer button:last-of-type');
   if(!btn||(!lab&&!editors.length&&!project)||!/^lesson-\d+$/.test(page.id))return;
   entries.push({page,btn,editors,lab,project,i:Number(page.id.slice(7))});
  });
 }
 if(!entries.length)return;
 const css=document.createElement('style');
 css.textContent='.practice-limit{box-sizing:border-box;display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap;width:100%;margin:16px 0 10px;padding:12px 14px;border:1px solid #b68b4d80;border-radius:12px;background:#d3982612;font:500 15px/1.45 system-ui;color:inherit;overflow-wrap:anywhere}.practice-limit[hidden]{display:none!important}.practice-limit b{font-variant-numeric:tabular-nums}.practice-limit[data-ready=true]{border-color:#3ea37790;background:#388e6612}.practice-held{opacity:.62!important;cursor:not-allowed!important}';
 document.head.append(css);
 const note=document.createElement('div'),clock=document.createElement('b'),hint=document.createElement('span');
 note.className='practice-limit';clock.setAttribute('role','timer');note.append(clock,hint);
 let current=null;
 const valid=x=>typeof x==='string'&&x.split('\n').some(line=>line.trim()&&!line.trim().startsWith('#'));
 function issue(e){
  if(e.kind==='python')return e.editors.some(c=>!valid(c.value))?'Введите код в каждое поле решения.':'';
  if(e.kind==='project')return !e.project?.value.trim()&&!seed?.work?.aiWorkStorage?.['lesson-'+e.i+'.project-link']&&!window.__aiWorkState?.aiWorkStorage?.['lesson-'+e.i+'.project-link']?'Заполните черновик или прикрепите работу.':'';
  if(e.kind==='lab'){
   if(!valid(e.lab?.value))return 'Редактор пуст. Введите код.';
   const store=window.__aiWorkState?.aiWorkStorage||seed.work.aiWorkStorage||{};
   const prefix='lesson-'+e.i+'.pandas-lab.';
   for(let n=1;n<=e.tasks;n++)if(!valid(store[prefix+n]))return 'Введите решение в задании '+n+' из '+e.tasks+'.';
   const keys=Object.keys(store).filter(k=>k.startsWith(prefix)&&/^(?:\d+|example-\d+)$/.test(k.slice(prefix.length)));
   if(!keys.length)return 'Внесите своё изменение в код примера.';
   if(keys.some(k=>!valid(store[k])))return 'Заполните очищенные редакторы в этом уроке.';
  }
  return '';
 }
 function draw(e){
  if(!e||e!==current)return;
  const seconds=Math.max(0,Math.ceil((e.until-performance.now())/1000));
  const msg=e.kind?issue(e):'';
  const hold=!e.previous&&(!e.kind||seconds>0||!!msg);
  e.btn.classList.toggle('practice-held',hold);
  if(hold)e.btn.setAttribute('aria-disabled','true');else e.btn.removeAttribute('aria-disabled');
  note.hidden=!!e.previous;
  if(e.previous)return;
  note.dataset.ready=String(!hold&&!seconds);
  const a=!e.kind?'Проверяем время…':seconds?'До завершения урока · '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0'):'Минимальное время прошло';
  const b=e.error||(seconds&&e.kind?'Минимальное время практики — 150 секунд. ':'')+msg;
  if(clock.textContent!==a)clock.textContent=a;
  if(hint.textContent!==b)hint.textContent=b;
  return hold;
 }
 async function start(e){
  if(!ready||e.pending||e.kind||e.previous||performance.now()<(e.retry||0))return;
  e.pending=true;
  try{
   const data=await request('POST',e.i+'-practice');
   if(data.previous)e.previous=true;
   else if(data.pending)e.retry=performance.now()+1800;
   else if(data.kind&&Number.isFinite(data.remaining)){
    e.kind=data.kind;e.first=data.first;e.tasks=data.tasks;e.until=performance.now()+data.remaining;e.error='';
   }else throw Error('timer');
  }catch{e.error='Нет подтверждения сервера. Повторяем проверку…';e.retry=performance.now()+5000}
  finally{e.pending=false;draw(e)}
 }
 function tick(){
  const e=entries.find(x=>!x.page.hidden&&x.page.getClientRects().length&&(!linux||!document.body.hasAttribute('data-supplement')));
  if(current!==e){
   if(current){current.btn.classList.remove('practice-held');current.btn.removeAttribute('aria-disabled')}
   current=e;note.remove();
   if(e){
    const row=e.btn.closest('footer,.lesson-footer,.lesson-end,.op-actions')||e.btn.parentElement;
    row.before(note);
   }
  }
  if(e){start(e);return draw(e)}
 }
 window.addEventListener('click',ev=>{
  if(!entries.some(x=>x.btn.contains(ev.target)))return;
  if(tick()&&current.btn.contains(ev.target)){
   ev.preventDefault();ev.stopImmediatePropagation();
   note.scrollIntoView({block:'nearest',behavior:'instant'});
  }
 },true);
 for(const type of ['module-ui-update','hashchange','pageshow','online'])window.addEventListener(type,()=>requestAnimationFrame(tick));
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)tick()});
 setInterval(()=>{if(!document.hidden)tick()},500);
 tick();
}

function bridge(action,exercise){return new Promise((resolve,reject)=>{const request='timer-'+crypto.randomUUID(),timeout=setTimeout(()=>{pending.delete(request);reject(Error('timeout'))},12000);pending.set(request,{resolve,reject,timeout});parent.postMessage({type:'exercise-time',request,action,exercise},'*')})}
window.addEventListener('message',e=>{if(e.source!==parent||e.data?.type!=='exercise-time-result')return;const p=pending.get(e.data.request);if(!p)return;clearTimeout(p.timeout);pending.delete(e.data.request);e.data.ok?p.resolve(e.data.data):p.reject(Object.assign(Error('save'),{status:e.data.status||0}))});
async function request(action,exercise){
 if(seed)return bridge(action,exercise);
 const r=await fetch('/exercise-time?course='+encodeURIComponent(course),{cache:'no-store',keepalive:action==='POST',...(action==='POST'?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({course,exercise,account_id:state.account_id,revision:state.revision})}:{})});
 if(!r.ok)throw Object.assign(Error('save'),{status:r.status,retry:Number(r.headers.get('Retry-After'))||0});return r.json();
}
function merge(data){state={...data,timers:{...state.timers,...data.timers}};if(data.now)offset=data.now-Date.now();ready=true;render()}
function duration(ms){const n=Math.max(0,Math.floor(ms/1000)),h=Math.floor(n/3600),m=Math.floor(n%3600/60),s=n%60;return [h,m,s].map(x=>String(x).padStart(2,'0')).join(':')}
function render(){
 for(const [key,p] of panels){
  const t=state.timers[key];
  p.label.hidden=own;
  const passed=p.box.dataset.codePassed==='true';
  const fixed=review||window.__COURSE_COMPLETED__||seed?.completedReview||passed;
  const end=passed?(state.accepted?.[key]??p.checkedAt??t?.last_edit):t?.last_edit;
  let text=fixed?'Время работы не зафиксировано':'Отсчёт начнётся с первой правки кода.';
  if(t)text=fixed?(passed?'Решено за ':'Время работы · ')+duration(end-t.started)
                 :'С первой правки · '+duration(Date.now()+offset-t.started);
  if(p.label.textContent!==(p.notice||text))p.label.textContent=p.notice||text;
  p.label.title=fixed?'От первой правки до проверки или последнего изменения':'С первой правки, включая перерывы';
 }
}
document.addEventListener('course-task-checked',event=>{
 const key=String(event.detail?.key),p=panels.get(key);
 if(!p||own||review)return;
 if(event.detail.passed&&p.box.dataset.codePassed==='true'){
  p.checkedAt??=Date.now()+offset;
  if(p.edited&&ready){
   p.edited=false;
   request('GET').then(merge).catch(()=>{p.edited=true});
  }
 }
 render();
});
// Keep one request in flight. Changing a field while saving queues its latest edit.
const queue=new Set();
let running=false,wakeup=0,retryAt=0,nextWrite=0,failures=0;
function schedule(){
 clearTimeout(wakeup);
 if(!queue.size||running||review||own)return;
 const first=Math.min(...Array.from(queue,k=>panels.get(k).due));
 const at=Math.max(first,retryAt,nextWrite);
 if(at<=Date.now())flush();
 else wakeup=setTimeout(flush,at-Date.now());
}
async function flush(){
 if(running||review||own)return;
 const now=Date.now();
 if(now<retryAt||now<nextWrite){schedule();return}
 const key=[...queue].find(k=>panels.get(k).due<=now);
 if(key===undefined&&ready){schedule();return}
 running=true;
 try{
  if(!ready)merge(await request('GET'));
  if(key!==undefined){
   const p=panels.get(key);
   queue.delete(key);
   const data=await request('POST',key);
   nextWrite=Date.now()+650;
   p.notice='';
   merge(data);
  }
  failures=0;retryAt=0;
 }catch(error){
  if(key!==undefined){
   const p=panels.get(key);
   if([400,401,403,404,409].includes(error.status)){
    queue.delete(key);
    p.notice='Обновите страницу для сохранения времени.';
   }else{
    queue.add(key);
    p.notice='Связь прервалась. Сохранение времени повторится автоматически.';
   }
  }
  const pause=Math.min(60,2**Math.min(6,++failures));
  retryAt=Date.now()+1000*Math.max(pause,error.status===429?10:0,Math.min(300,error.retry||0));
  render();
 }finally{running=false;schedule()}
}
function expedite(){
 for(const key of queue)panels.get(key).due=0;
 schedule();
}
function scan(){
 const selector='.practice-editor[data-editor-key], [data-compiler-key], [data-exercise-key]:has(textarea), .compiler, .code-editor';
 document.querySelectorAll(selector).forEach((box,index)=>{
 const code=box.querySelector(':scope > .solution-editor > textarea')||box.querySelector('textarea:not(.python-stdin)');if(!code)return;
 const key=box.dataset.editorKey||box.dataset.compilerKey||box.dataset.exerciseKey||code.id||box.id||'compiler-'+index;
 if(panels.get(key)?.code===code||panels.get(key)?.code.isConnected)return;const label=document.createElement('span');label.className='exercise-time';label.dataset.exercise=key;code.insertAdjacentElement('afterend',label);
 const p={label,box,code,last:code.value,due:0,notice:""};panels.set(key,p);
 code.addEventListener('input',()=>{const changed=code.value!==p.last;p.last=code.value;if(!changed||review||own||code.readOnly||code.disabled)return;const now=Date.now();
 p.edited=true;p.checkedAt=null;
 if(state.accepted)delete state.accepted[key];
 render();
 if(state.timers[key]||queue.has(key))return;
 if(!queue.has(key))p.firstPending=now;
 p.due=state.timers[key]||running?Math.min(now+750,(p.firstPending||now)+5000):now;
 queue.add(key);schedule();
 });
 });render();
}
scan();
new MutationObserver(entries=>{
 if(entries.some(e=>[...e.addedNodes].some(n=>n.nodeType===1)))scan();
}).observe(document.body,{childList:true,subtree:true});
document.addEventListener('course-profile-change',()=>{for(const p of panels.values())p.last=p.code.value});
if(!review&&!own){
 flush();
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",practiceClock,{once:true});else practiceClock();
 setInterval(render,1000);
 window.addEventListener('online',expedite);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)expedite()});
 window.addEventListener('pagehide',expedite);
}
})();
