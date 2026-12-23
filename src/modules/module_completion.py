"""Student-only completion flow. Staff previews and oral-exam copies stay separate."""
import json


def watch(course,account,revision,policy_tag='',finished=False):
    # The broadcast is only a wake-up signal. The other tab rechecks the
    # authenticated endpoint, never data supplied by a sibling tab.
    url='/progress?status=1' if course=='python' else '/modules/custom/'+course+'/access'
    return ('<script>'+WATCH.replace('PARAMS',json.dumps([course,account,revision,url,policy_tag,finished]).replace('<','\\u003c'))+'</script>')


WATCH=r"""
(()=>{
 const [course,account,revision,url,policy_tag,finished]=PARAMS;
 let channel,checking=false,leaving=false;
 function reload(){
   if(leaving)return;
   leaving=true;
   document.querySelectorAll('iframe.course-frame,main').forEach(el=>el.inert=true);
   location.reload();
 }
 window.notifyModuleFinished=()=>{
   try{channel?.postMessage(course)}catch{}
   reload();
 };
 async function check(){
   if(checking||leaving||document.hidden)return;
   checking=true;
   try{
     const r=await fetch(url,{cache:'no-store'});
     if(r.redirected||[401,403,404].includes(r.status)){location.replace('/modules');return}
     if(!r.ok)return;
     const state=await r.json();
     if(state.account_id!==account||state.revision!==revision||state.lesson_policy!==policy_tag||state.finished!==finished)reload();
   }catch{}finally{checking=false}
 }
 try{channel=new BroadcastChannel('portal-module-state');channel.onmessage=e=>{if(e.data===course)check()}}catch{}
 window.addEventListener('focus',check);
 window.addEventListener('pageshow',e=>{if(e.persisted)check()});
 document.addEventListener('visibilitychange',check);
 setInterval(check,6500);
})();
"""


def python_student(document):
    document=document.replace('Завершить курс'.encode(),'Завершить урок'.encode())
    document=document.replace('Курс завершён'.encode(),'Модуль завершён'.encode())
    document=document.replace(b'JSON.stringify({completed:submittedWork.completed,work:submittedWork,',
        b'JSON.stringify({finish:completing && requestedCompleted===pages.length,completed:submittedWork.completed,work:submittedWork,')
    document=document.replace(b"if (result.redirect === '/modules') { location.assign(result.redirect); return; }",
                              b"if (result.redirect === '/modules') { window.notifyModuleFinished(); return; }")
    document=document.replace(b'if(response.status===401||response.status===403){authPaused=true;',
        b"if(response.headers.get('X-Module-Finished')==='1'){courseFinished=true;location.reload();return null;}if(response.status===401||response.status===403){authPaused=true;")
    # Start with the trusted server copy, including during slow/offline hydration.
    document=document.replace(b'work.completed = 0;',b'work = window.__KAB_RESTORE__ || work;')
    document=document.replace(b'if(!authPaused)syncWork();',b'if(!authPaused && localEdits)syncWork();')
    document=document.replace(b'let syncTimer, inFlight=null',b'let localEdits=false,syncTimer, inFlight=null')
    document=document.replace(b'const saved=write(profileKey(),work);', b'localEdits=true;const saved=write(profileKey(),work);')
    document=document.replace(b'if(sameRevision) for(const section', b'if(sameRevision && Number(local.completed)===data.completed) for(const section')
    document=document.replace(b'...(local[section]||{})};', b'...Object.fromEntries(Object.entries(local[section]||{}).filter(([k,v])=>!(k in (data.work?.[section]||{})) || (section==="drafts" && Number(k.split("-")[0])===data.completed && String(v).trim())))};')
    return document


def prepare_extra(source,linux):
    source=source.replace("'Завершить модуль'","'Завершить урок'")
    if linux:
        return source.replace("parent.postMessage({type:'course-save',work:{completed,terminal:",
            "parent.postMessage({type:'course-save',finish:completed===totalLessons,work:{completed,terminal:")
    if 'window.aiLlmModule' in source:
        # A local draft may outlive a reset. Restore answers, but derive the
        # navigation boundary exclusively from the server's saved progress.
        source=source.replace('  data.unlocked=Number.isInteger(data.unlocked)?',
            """  data.unlocked=window.courseSeed.work.completed;
  data.finished=Boolean(window.courseSeed.completedReview);
  data.unlocked=Number.isInteger(data.unlocked)?""")
        source=source.replace('if(!adminOwn&&!readonly){const questions=',
            'if(readonly&&!adminOwn){if(current+1<lessons.length)choose(current+1);return;}if(!adminOwn&&!readonly){const questions=')
        return source.replace('}).disabled=(readonly&&!adminOwn)||',
                              '}).disabled=(readonly&&!adminOwn&&current===lessons.length-1)||')
    if 'function firstUnfinished()' not in source:return source
    source=source.replace("'Урок завершён'","'Модуль завершён'")
    # Some earlier templates disabled even the Next button when viewing a submission.
    source=source.replace("if(window.courseSeed?.review||window.courseSeed?.readOnly)return;",
        """if(window.courseSeed?.completedReview){if(index+1<lessons.length)openLesson(index+1);return}
    if(window.courseSeed?.review||window.courseSeed?.readOnly)return;""") if 'if(window.courseSeed?.completedReview)' not in source else source
    # Keep the initial completed prefix in sync with the server, even after a
    # reset or when a browser has stale lesson IDs from a previous session.
    source=source.replace("function firstUnfinished() {",
        """completedIds=new Set(lessons.slice(0,window.courseSeed.work.completed).map(lesson=>lesson.id));
function firstUnfinished() {""")
    # Push lesson transitions immediately. Debounce edits, never a transition to a
    # new lesson, so rapid clicks cannot skip an intermediate server checkpoint.
    return source.replace("window.__aiWorkTimer = setTimeout(() => parent.postMessage({type:'course-save',work},'*'),450);",
        """if(key==='completed-lessons'){
      const finish=work.completed===window.courseSeed.lessons;
      parent.postMessage({type:'course-save',finish,work},'*');
    }else if(work.completed<window.courseSeed.lessons){
      window.__aiWorkTimer=setTimeout(()=>parent.postMessage({type:'course-save',work},'*'),450);
    }""")


# Run only in a student's finished document, after saved answers have been rendered.
# Navigation, media playback, copying, search and theme controls remain interactive.
LOCKED=r"""<style>
body[data-module-finished] :is(.op-quiz,.selftest) button:disabled{cursor:default!important}
body[data-module-finished] :is(.op-quiz,.selftest) [aria-pressed=true]:disabled{opacity:1!important}
body[data-module-finished] :is(textarea,input):read-only{cursor:text}
body[data-module-finished] :is(.lab-input,#command,#reset,#trial,#result-form){display:none!important}
body[data-module-finished] .module-final-state{font-size:14px;line-height:1.55;border:1px solid #b9924866;border-radius:10px;padding:10px 12px;margin:12px 0}
</style><script>
(()=>{
 const body=document.body;body.dataset.moduleFinished='';
 const edit='textarea,input:not([type=hidden]),select,[contenteditable=true]';
 const actions='.selftest button,.op-quiz button,.multi-quiz button,.offline-quiz button,.self-check button,[data-question] button,[data-check-answer],.practice-editor button:not(.copy-practice),#command button,#verify-result,#run-copy,#reset,button[type=submit],button[type=reset],.trial-run';
 const allowed='.tool-rail,.tool-anchor,nav,.lesson-footer,.lesson-end,.op-actions,.lesson-player,.video-player,.player-controls,.reading-controls,[data-out],.copy-practice,.code-block__clipboard,[type=search],[type=range],#theme,#theme-toggle,#lab-download';
 function protect(el){
   if(el.closest(allowed))return;
   if(el.matches('[contenteditable=true]')){el.contentEditable='false';return}
   if(el.matches('textarea,input:is([type=text],[type=number],[type=email],[type=url],[type=password],:not([type]))')){
     if(!el.readOnly)el.readOnly=true;
     return;
   }
   // The exercise picker only navigates between submitted solutions.
   if(el.matches('select.lab-choose')&&el.closest('.practice-kit')&&!el.closest('form,[data-question],.pd-pairs'))return;
   if(!el.disabled)el.disabled=true;
 }
 const selector=edit+','+actions;
 function seal(root){
   if(root.matches(selector))protect(root);
   root.querySelectorAll(selector).forEach(protect);
 }
 seal(body);
 new MutationObserver(list=>{
   for(const item of list){
     if(item.type==='attributes'){if(item.target.matches(selector))protect(item.target);continue}
     for(const el of item.addedNodes)if(el.nodeType===1)seal(el);
   }
 }).observe(body,{childList:true,subtree:true,attributes:true,attributeFilter:['readonly','disabled','contenteditable']});
 document.addEventListener('beforeinput',e=>{if(e.target.closest('textarea,input,[contenteditable]')&&!e.target.closest(allowed))e.preventDefault()},true);
 document.addEventListener('submit',e=>{e.preventDefault();e.stopImmediatePropagation()},true);
 if(!window.courseSeed){
   const main=document.querySelector('main');
   const label=document.createElement('p');label.className='module-final-state';
   label.textContent='Модуль завершён · Только просмотр';
   label.setAttribute('role','status');
   if(main)main.prepend(label);
 }
})();
</script>"""


def finish_row(done):
    # This is informational. Only the validated last submission opens the
    # confirmation page. The extra row is never a numbered assessment.
    return r"""<style>
    nav .module-end-step{display:grid!important;grid-template-columns:18px minmax(0,1fr);gap:5px 9px;border-top:1px solid #91857552;margin:16px 5px 6px;padding:16px 6px 8px;color:inherit;font:650 14px/1.4 system-ui;overflow-wrap:anywhere}
    nav .module-end-step svg{color:#df9920;width:18px;height:18px;margin:1px 0}
    nav .module-end-step small{grid-column:2;opacity:.8;color:inherit;font:400 12px/1.5 system-ui}
    </style><script>
    (()=>{
      function add(){
        const nav=document.querySelector('#module-lessons,body>nav:not(.breadcrumbs),#layout>nav,.ai-module-nav');
        if(!nav||nav.querySelector('.module-end-step'))return;
        const item=document.createElement('div');
        item.className='module-end-step';
        item.innerHTML='<svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M3 19V3Q7 0 11 3T17 3V12Q14 14 10 12T3 12" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round"/></svg><span>Завершение модуля</span><small>STATUS</small>';
        nav.append(item)
      }
      add();addEventListener('DOMContentLoaded',add);addEventListener('module-ui-update',add);
      const nav=document.querySelector('#module-lessons,body>nav:not(.breadcrumbs),#layout>nav,.ai-module-nav');
      if(nav)new MutationObserver(add).observe(nav,{childList:true})
    })();
    </script>""".replace('STATUS','✓ Модуль завершён' if done else 'После всех заданий · Без таймера')

LOCKED+=finish_row(True)
NOTE=finish_row(False)+r"""<style>
.module-finish-note{flex:1 0 100%;min-width:0;max-width:100%;margin:8px 0 0;
font:inherit;font-size:14px;line-height:1.5;color:inherit;opacity:.86;overflow-wrap:anywhere}
</style><script>
(()=>{
 function mark(){
   const pages=document.querySelectorAll('.lesson-page');
   const last=pages[pages.length-1];
   const button=window.courseSeed?.course==='b2604ac001000001'?document.querySelector('#next'):
     last?.querySelector('.lesson-complete,.lesson-footer button:last-child')||
     [...document.querySelectorAll('main button')].find(b=>b.textContent.trim()==='Завершить урок');
   if(!button)return;
   const node=document.getElementById('module-finish-note');
   if(button.textContent.trim()!=='Завершить урок'){
     if(node)node.hidden=true;
     return;
   }
   if(node?.isConnected){node.hidden=false;return}
   const hint=document.createElement('p');
   hint.id='module-finish-note';hint.className='module-finish-note';
   hint.textContent='Далее — итоги модуля. На итоговой странице нет заданий и таймера.';
   button.setAttribute('aria-describedby',hint.id);
   (button.closest('footer,.lesson-footer')||button.parentElement).after(hint);
 }
 mark();window.addEventListener('module-ui-update',mark);
 window.addEventListener('hashchange',()=>requestAnimationFrame(mark));
})();
</script>"""
