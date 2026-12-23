(()=>{
if(window.__KAB_AI_WORK__)return;
if(window.aiLlmModule){
 const seed=window.courseSeed,api=window.aiLlmModule;
 document.body.classList.add('portal-native-llm');
 let pending,timer,last=Number(seed.work.completed)||0;
 const initial=seed.work.native?.data||{unlocked:Math.min(Number(seed.work.completed)||0,Math.max(0,seed.lessons-1)),current:0,finished:(Number(seed.work.completed)||0)>=seed.lessons,answers:{},notes:{}};
 if(seed.completedReview){initial.finished=true;initial.unlocked=seed.lessons-1}
 api.configure({person:seed.profile,work:initial,mode:(seed.review||seed.readOnly)?'review':'student',theme:document.documentElement.dataset.theme});
 const theme=document.getElementById('theme-toggle');if(theme)theme.hidden=true;
 const exp=document.getElementById('export');if(exp)exp.hidden=!seed.canExport;
 function emit(detail){
  if(seed.review||seed.adminOwn||seed.readOnly)return;
  const data=detail.data||{},completed=data.finished?seed.lessons:Math.max(0,Math.min(Number(data.unlocked)||0,seed.lessons));
  pending={...seed.work,completed,native:detail};clearTimeout(timer);
  if(completed>last){
   last=completed;
   parent.postMessage({type:'course-save',work:pending,finish:data.finished===true},'*');
  }else if(last<seed.lessons)timer=setTimeout(()=>parent.postMessage({type:'course-save',work:pending},'*'),400);
 }
 document.addEventListener('ai-llm-work-change',e=>emit(e.detail));
 window.addEventListener('message',e=>{
  if(e.source!==parent)return;
  if(e.data?.type==='course-theme')api.configure({theme:e.data.mode});
  if(e.data?.type==='course-go'&&/^#lesson-[0-9]+$/.test(e.data.hash))location.hash=e.data.hash;
 });
 return;
}

 const seed=window.courseSeed,controls=[...document.querySelectorAll('input,textarea,select')].filter(el=>!el.closest('.profile-gate'));
 let timer,current={...seed.work},complete=Number(seed.work.completed)||0,finish=false;
 const readOnly=seed.review||seed.readOnly||seed.completedReview;
 function collect(){
  const native=window.courseNative||{};
  return {...current,...native,completed:Math.max(complete,Number(native.completed)||0),controls:controls.map(el=>({value:el.value,checked:el.checked}))};
 }
 function save(){if(readOnly||seed.adminOwn)return;clearTimeout(timer);timer=setTimeout(()=>{current=collect();parent.postMessage({type:'course-save',work:current,finish},'*');},450);}
 const saved=seed.work.controls;
 if(Array.isArray(saved))controls.forEach((el,i)=>{if(saved[i]){el.value=saved[i].value??'';if('checked'in saved[i])el.checked=!!saved[i].checked;}});
 controls.forEach(el=>{el.addEventListener('input',save);el.addEventListener('change',save);
  if(readOnly){if(el.tagName==='TEXTAREA'||['text','number','email',''].includes(el.type))el.readOnly=true;else el.disabled=true;}
 });
 window.addEventListener('course-native',save);
 document.addEventListener('click',e=>{
  if(readOnly)return;
  const btn=e.target.closest('.lesson-complete');
  if(btn){const page=btn.closest('.lesson-page');const index=[...document.querySelectorAll('.lesson-page')].indexOf(page);if(index>=0&&index<=complete){complete=Math.max(complete,index+1);finish=complete===seed.lessons;save();}}
 });
 if(!seed.adminOwn&&!seed.review){
  const pages=document.querySelectorAll('.lesson-page');
  const end=pages[seed.lessons-1]?.querySelector('.lesson-complete');
  if(end){end.textContent=readOnly?'Модуль завершён':'Завершить урок';end.disabled=readOnly}
 }
 window.addEventListener('message',e=>{if(e.source!==parent)return;if(e.data?.type==='course-theme'){document.documentElement.dataset.theme=e.data.mode;return;}if(e.data?.type!=='course-go')return;if(/^#lesson-[0-9]+$/.test(e.data.hash))location.hash=e.data.hash;});
})();
(()=>{const seed=window.courseSeed;if(!seed?.profile||seed.adminOwn||seed.review)return;const mark=document.createElement('div');mark.id='learning-watermark';mark.textContent=seed.profile.name+' · '+seed.profile.group;mark.style.cssText='position:fixed;right:12px;bottom:8px;z-index:90;pointer-events:none;opacity:.27;font:11px system-ui;max-width:70vw;text-align:right';document.body.append(mark)})();
