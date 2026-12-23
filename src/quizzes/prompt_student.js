(()=>{
  'use strict';
  const {request,clock,escape:esc}=window.PQ;
  const view=document.getElementById('pq-view'),notice=document.getElementById('pq-notice');
  const root=view.closest('main'),title=root.querySelector('h1'),kicker=root.querySelector('.pq-kicker');
  let state,answers=[],index=0,syncAt=0,busy=false,dirty=false,finish=false,expired=false,polling=false,generation=0;
  let saveTimer,uncertain=null;
  const field=id=>document.getElementById('pq-'+id);
  const active=()=>state?.status==='running' && !state.submitted;
  const left=()=>Math.max(0,Math.ceil(state.ends-state.now-(performance.now()-syncAt)/1000));
  const identity=()=>'<span class="pq-muted">'+esc(state.name)+' · '+esc(state.group)+'</span>';
  const count=()=>answers.filter(a=>a!==null).length;
  const quantity=(n,one,few,many)=>n+' '+(n%100>=11&&n%100<=14?many:n%10===1?one:n%10>=2&&n%10<=4?few:many);
  const form=()=>'<form id="pq-join" class="pq-card pq-stack"><label for="pq-key">'+(state.status==='closed'?'Код следующего квиза':'Код лобби')+'</label>'+
    '<div class="pq-row"><input type="text" id="pq-key" autocomplete="off" inputmode="numeric" maxlength="6" pattern="[0-9]{6}" placeholder="000000" aria-describedby="pq-info" required>'+
    '<button type="submit">Войти в лобби</button></div><span class="pq-muted" id="pq-info">Введите шестизначный код от преподавателя. Таймер начнётся одновременно для всей группы.</span></form>';
  const joinable=()=>['idle','closed'].includes(state?.status);
  const summary=q=>quantity(q.total,'вопрос','вопроса','вопросов')+' · '+quantity(q.minutes,'минута','минуты','минут');
  const invitations=()=>state.events||[];
  let confirming=null;
  const verdict=i=>state.verdicts?.[i];
  function outfitCard(){
    return '<div class="pq-card qp-look"><span class="qp-portrait">'+window.QuizArt.draw(state.look,'idle')+
        '</span><div><strong>'+esc(state.name)+'</strong><div class="pq-muted">'+esc(state.group)+'</div></div>'+
        '<button type="button" id="pq-dress" class="pq-soft">Гардероб</button></div>';
  }
  function dress(){
    if(active()||busy)return;
    window.unlocks=state.unlocks;window.QuizCloset.open(state.look,async look=>{
      if(busy)throw new Error('Дождитесь подключения и повторите.');
      if(active())throw new Error('Квиз уже запущен.');
      busy=true;generation++;
      try{
        apply(await request('wardrobe',{look}));
        // Refresh the portrait when the student uses the default profile avatar.
        document.querySelectorAll('img[src^="/account-ui/avatar/"]').forEach(img=>{
          const url=new URL(img.src);
          if(url.searchParams.get('v')==='0'){
            url.searchParams.set('look',Date.now());img.src=url.href;
          }
        });
      }finally{busy=false}
    });
  }
  function lobbyGallery(){
    const target=field('gallery');
    if(!target)return;
    const students=state.players||[];
    target.innerHTML='<h2>В лобби · '+students.length+'</h2>'+window.QuizStage.lobby(students);
  }
  function results(s){
    const art=(key,alt)=>'<span class="qp-result"><span class="qp-small">'+
      window.QuizArt.draw(s.runLook||s.look,key)+'</span>'+alt+'</span>';
    return '<div class="qp-outcomes" aria-label="Ответы по вопросам">'+
      Array.from({length:s.total},(_,i)=>{
        const result=s.verdicts?.[i];
        const word=result===true?'Верно':result===false?'Неверно':'Без ответа';
        return '<div class="qp-answer-status" data-grade="'+(result??'blank')+'" aria-label="Вопрос '+(i+1)+'. '+word+'">'+
          '<b>№ '+(i+1)+'</b>'+art(result===true?'happy':result===false?'sad':'idle',word)+'</div>'
      }).join('')+'</div>';
  }
  function reaction(){
    const result=verdict(index),fixed=result!==undefined;
    const status=field('grade'),button=field('confirm');
    const motion=result===true?'happy':result===false?'sad':'idle';
    const mini=field('mini');
    mini.innerHTML=window.QuizArt.draw(state.look,motion);
    button.hidden=fixed;
    if(fixed){
      field('options').querySelectorAll('button,input,textarea').forEach(el=>el.disabled=true);
      status.dataset.grade=String(result);
      const label=document.createElement('span');
      label.textContent=(result?'Верно!':'Неверно.')+' Ответ зафиксирован.';
      status.replaceChildren(mini,label);
    }else{
      if(mini.parentNode===status)field('n').closest('.pq-strip').prepend(mini);
      delete status.dataset.grade;
      status.textContent='После подтверждения изменить ответ нельзя.';
    }
  }
  function checkedNow(){
    notice.textContent='';delete notice.dataset.network;
    confirming=null;
    dirty=false;
    question();
    field('grade').scrollIntoView({block:'nearest',behavior:'instant'});
  }
  function events(){
    const panel=field('events');
    if(!panel)return;
    const items=invitations();
    panel.hidden=!items.length;
    panel.innerHTML='<h2>Квизы вашей группы</h2>'+items.map(event=>{
      const waiting=event.status==='waiting';
      return '<article class="pq-invite pq-card pq-row"><div><strong>'+esc(event.title)+'</strong>'+
        '<div class="pq-muted">'+summary(event)+'</div></div>'+
        (waiting?'<button type="button" data-event="'+esc(event.id)+'">Присоединиться</button>':
          '<span class="pq-pill">Квиз начался · набор закрыт</span>')+'</article>';
    }).join('');
  }
  function followInvitation(){
    const url=new URL(location.href),target=url.searchParams.get('event');
    if(url.searchParams.has('outfit')){
      url.searchParams.delete('outfit');history.replaceState(history.state,'',url);
      if(!active())dress();
    }
    if(target===null)return;
    url.searchParams.delete('event');
    history.replaceState(history.state,'',url);
    if(state.id!=null&&String(state.id)===target)return;
    if(!joinable()){
      notice.textContent='Вы уже участвуете в другом квизе.';
      return;
    }
    const event=invitations().find(item=>String(item.id)===target);
    if(event?.status==='waiting')lobby('joinEvent',{id:event.id});
    else notice.textContent=event?.status==='running'?'Квиз уже начался. Набор закрыт.':'Приглашение недоступно. Уточните у преподавателя, открыто ли лобби.';
  }
  function render(){
    closePicture();
    if(active())window.QuizCloset.close();
    const s=state;
    root.classList.toggle('pq-live',!!active());
    title.textContent=s.status==='idle'?'Подключиться к квизу':s.title;
    kicker.textContent=s.status==='idle'?'':summary(s);
    if(active()){
      view.innerHTML='<div class="pq-stack">'+
        '<div class="pq-row pq-strip"><span id="pq-mini" class="qp-small" aria-hidden="true"></span><div class="qp-saveinfo"><strong id="pq-n"></strong><div class="pq-muted" id="pq-saved" role="status"></div></div><strong class="pq-timer" id="pq-timer" role="timer"></strong></div>'+
        '<section class="pq-card pq-stack"><h2 id="pq-text" tabindex="-1"></h2><button type="button" id="pq-picture" class="pq-soft" hidden><img alt="Иллюстрация к вопросу"><span>Увеличить изображение</span></button><div class="pq-muted" id="pq-instruction"></div><div id="pq-options" class="pq-stack" role="group" aria-labelledby="pq-text"></div>'+
        '<div class="qp-confirm"><button type="button" id="pq-confirm" class="pq-soft">Подтвердить ответ</button><span class="pq-muted" id="pq-grade" role="status"></span></div>'+
        '<div class="pq-row"><button id="pq-prev" class="pq-soft">Назад</button><button id="pq-next">Далее →</button></div></section>'+
        '<nav id="pq-grid" aria-label="Перейти к вопросу"></nav><div class="pq-row">'+identity()+'<button id="pq-submit" class="pq-soft">Сдать квиз</button></div></div>';
      field('grid').hidden=s.total===1;
      field('prev').hidden=s.total===1;
      question();tick();showQuestion();
      return;
    }
    let html='';
    if(s.status==='waiting'){
      html='<div class="pq-card pq-stack"><div class="pq-row"><strong class="pq-success">Вы в лобби</strong></div>'+
        '<p>Ждём запуска преподавателем. Первый вопрос появится автоматически.</p><p class="pq-muted">Условия ответа указаны под каждым вопросом. Можно менять черновики до сдачи. Нажмите «Подтвердить ответ», чтобы зафиксировать выбор и увидеть реакцию персонажа. Когда время выйдет, засчитаются сохранённые ответы. При равных баллах выше тот, кто быстрее нажал «Сдать квиз».</p>'+
        '<div><button class="pq-soft" id="pq-leave">Выйти из лобби</button></div></div><section id="pq-gallery" class="pq-card pq-stack"></section>';
    }else if(s.status==='running'){
      html='<div class="pq-card pq-stack"><strong class="pq-success">Квиз сдан</strong><p>Сохранено ответов — '+s.count+' из '+s.total+'. Результат появится, когда квиз завершится для всей группы.</p></div>';
    }else{
      if(s.status==='closed'){
        const place=s.rank ? '<strong class="pq-success qs-own-place">'+s.rank+'-е место · '+(s.auto?'Автосдача':'Время')+' '+esc(s.timeLabel)+'</strong>' :
          '<span class="pq-muted qs-own-place">Без места. Нет сохранённых ответов.</span>';
        html=s.started?'<div class="pq-card pq-stack"><strong>Квиз завершён</strong><div class="pq-code pq-score">'+s.score+' из '+s.total+'</div>'+place+'<span class="pq-muted">Верных ответов — '+s.score+' · Без ответа — '+(s.total-s.count)+'</span>'+results(s)+'</div>':
          '<p>Преподаватель закрыл лобби до начала квиза.</p>';
      }
      html+='<section class="pq-stack" id="pq-events" hidden></section>'+form();
    }
    view.innerHTML='<div class="pq-stack"><div id="pq-outfit">'+outfitCard()+'</div>'+html+'</div>';
    lobbyGallery();events();
  }
  function closePicture(){
    const dialog=field('image-dialog');
    if(dialog?.open)dialog.close();
  }
  function expandPicture(){
    const src=field('picture').querySelector('img').getAttribute('src');
    if(!src)return;
    const dialog=document.createElement('dialog');
    dialog.id='pq-image-dialog';
    dialog.setAttribute('aria-label','Изображение к вопросу');
    dialog.innerHTML='<div class="pq-row"><button type="button" class="pq-soft" aria-pressed="false">Увеличить</button><button type="button">Закрыть</button></div><div class="pq-image-area"><img alt="Иллюстрация к вопросу"></div>';
    dialog.querySelector('img').src=src;
    const [zoom,close]=dialog.querySelectorAll('button');
    zoom.onclick=()=>{
      const enlarged=dialog.classList.toggle('pq-zoom');
      zoom.setAttribute('aria-pressed',String(enlarged));
      zoom.textContent=enlarged?'Уместить':'Увеличить';
    };
    close.onclick=()=>dialog.close();
    dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
    dialog.onclose=()=>dialog.remove();
    root.append(dialog);
    dialog.showModal();
  }
  function question(){
    closePicture();
    const q=state.questions[index];
    field('n').textContent='Вопрос '+(index+1)+' из '+state.total;
    field('text').innerHTML=window.PQ.formatted(q.text);
    const picture=field('picture'),img=picture.querySelector('img');
    picture.hidden=!/^data:image\/(?:jpeg|png|webp);base64,/i.test(q.image||'');
    if(picture.hidden)img.removeAttribute('src');else img.src=q.image;
    const options=field('options'),answer=answers[index];
    if(q.kind==='text'){
      field('instruction').textContent='Напишите свой ответ.';
      options.innerHTML='<textarea id="pq-written" rows="4" maxlength="300" aria-labelledby="pq-text" aria-describedby="pq-limit" placeholder="Ваш ответ" autocomplete="off"></textarea><span class="pq-muted" id="pq-limit"></span>';
      field('written').value=answer||'';
      field('limit').textContent=field('written').value.length+' из 300';
    }else if(q.kind==='multi'){
      field('instruction').textContent='Отметьте все подходящие варианты.';
      options.innerHTML=q.options.map((a,j)=>'<label class="pq-option pq-check"><input type="checkbox" data-option="'+j+'"'+(answer?.includes(j)?' checked':'')+'><bdi class="pq-answer">'+window.PQ.formatted(a,true)+'</bdi></label>').join('');
    }else{
      field('instruction').textContent='Выберите один вариант.';
      options.innerHTML=q.options.map((a,j)=>'<button class="pq-option" data-option="'+j+'" aria-pressed="'+(answer===j)+'"><span>'+('АБВГДЕЖЗИК'[j]||j+1)+'</span><bdi class="pq-answer">'+window.PQ.formatted(a,true)+'</bdi></button>').join('');
    }
    if(q.text.startsWith('Выберите схему') && q.options.every(a=>a.includes(' → '))){
      options.querySelectorAll('.pq-answer').forEach((el,j)=>{
        el.replaceChildren();
        el.style.cssText='display:flex;flex-wrap:wrap;align-items:center;gap:6px;min-width:0';
        q.options[j].split(' → ').forEach((part,k)=>{
          const step=document.createElement('span');
          step.style.cssText='display:inline-flex;gap:6px;align-items:center;min-width:0;max-width:100%';
          if(k)step.append('→');
          const box=document.createElement('span');
          box.textContent=part;
          box.style.cssText='border:1px solid #d9953388;border-radius:9px;background:#efa62716;padding:6px 9px;overflow-wrap:anywhere;min-width:0';
          step.append(box);
          el.append(step);
        });
      });
    }
    field('grid').innerHTML=answers.map((v,i)=>'<button aria-label="Вопрос '+(i+1)+(verdict(i)!==undefined?(verdict(i)?', верно':', неверно'):v!==null?', ответ выбран':'')+'" data-grade="'+(verdict(i)??'draft')+'" data-index="'+i+'" aria-current="'+(i===index)+'" data-done="'+(v!==null)+'">'+(i+1)+'</button>').join('');
    field('next').textContent=index===state.total-1?'Сдать квиз':'Далее →';
    field('prev').disabled=index===0;
    field('submit').hidden=index===state.total-1;
    reaction();
    saved();
  }
  function saved(){
    if(!field('saved'))return;
    field('saved').textContent=expired?'Обновляем статус…':finish?'Сдаём работу…':confirming!==null?'Проверяем…':dirty?'Сохраняем…':'Сохранено ответов — '+count()+' из '+state.total;
    view.inert=finish||expired||confirming!==null;
    field('confirm').disabled=answers[index]===null||confirming!==null;
  }
  function record(value,delayed=false){
    if(!active()||finish||expired||!left()||confirming!==null||verdict(index)!==undefined)return;
    if(JSON.stringify(answers[index])===JSON.stringify(value))return;
    answers[index]=value;
    // Invalidate an earlier poll before a debounced write starts.
    generation++;dirty=true;
    const node=field('grid').children[index];
    node.dataset.done=String(value!==null);
    node.setAttribute('aria-label','Вопрос '+(index+1)+(value!==null?', ответ выбран':''));
    saved();clearTimeout(saveTimer);
    if(delayed&&left()>2)saveTimer=setTimeout(flush,350);
    else flush();
  }
  function captureText(){
    const area=field('written');
    if(!area)return;
    field('limit').textContent=area.value.length+' из 300';
    record(area.value.trim()||null,true);
  }
  view.addEventListener('input',e=>{
    if(e.target.id==='pq-written')captureText();
  });
  view.addEventListener('change',e=>{
    if(!e.target.matches('#pq-options input[type=checkbox]'))return;
    const selected=Array.from(field('options').querySelectorAll('input:checked'),item=>Number(item.dataset.option));
    record(selected.length?selected:null);
  });
  function jump(n){
    if(n<0 || n>=state.total)return;
    captureText();flush();
    index=n;question();
    showQuestion();
  }
  function showQuestion(){
    field('text').focus({preventScroll:true});
    // The timer is sticky, so scroll to the non-sticky container on every question.
    requestAnimationFrame(()=>view.scrollIntoView({block:'start',behavior:'instant'}));
  }
  // Questions belong to a single immutable room. Never reuse them in another quiz.
  function withQuestions(s){
    if(s.unchangedQuestions && s.id===state?.id && state?.questions)s.questions=state.questions;
    return s;
  }
  function apply(s){
    const continuing=active()&&s.id===state.id&&s.questions&&s.version===state.version;
    const changedPlayers=JSON.stringify(state?.players)!==JSON.stringify(s.players);
    const changedLook=JSON.stringify(state?.look)!==JSON.stringify(s.look);
    const eventsChanged=JSON.stringify(state?.events)!==JSON.stringify(s.events);
    const unchanged=state&&s.id===state.id&&state.status===s.status&&state.submitted===s.submitted&&!s.questions;
    state=s;
    syncAt=performance.now();
    if(continuing&&!expired || unchanged){
      if(eventsChanged)events();
      if(changedPlayers)lobbyGallery();
      if(changedLook&&field('outfit'))field('outfit').innerHTML=outfitCard();
      return;
    }
    clearTimeout(saveTimer);uncertain=null;
    dirty=false;finish=false;confirming=null;expired=false;view.inert=false;
    if(active()){
      answers=s.answers.slice();
      const firstUnanswered=answers.indexOf(null);
      index=firstUnanswered===-1?s.total-1:firstUnanswered;
    }
    render();
  }
  async function refresh(){
    if(window.PQ.ended||busy||polling||document.hidden)return;
    if((dirty||confirming!==null) && !expired){flush();return}
    polling=true;
    const stamp=generation;
    try{
      const s=state?.questions ? await request(null,{known:state.id}) : await request();
      if(stamp!==generation)return;
      if(notice.dataset.network){notice.textContent='';delete notice.dataset.network}
      apply(withQuestions(s));
      followInvitation();
    }catch(e){
      if(!window.PQ.ended&&stamp===generation){notice.dataset.network='1';notice.textContent=e.message+' Повторяем подключение…'}
    }finally{polling=false}
  }
  async function lobby(action,fields){
    if(busy)return;
    busy=true;generation++;view.inert=true;notice.textContent='';
    try{apply(await request(action,fields))}
    catch(e){notice.textContent=e.message;field('key')?.select()}
    finally{busy=false;view.inert=false}
  }
  async function flush(){
    if(!active()||busy||expired||(!dirty&&!finish&&confirming===null))return;
    generation++;busy=true;clearTimeout(saveTimer);
    // Text and option lists are replaced, never mutated, so this snapshot stays stable.
    const submitting=finish,values=answers.slice(),commit=confirming;
    let retry=false;
    try{
      // A timeout may mean a committed write lost its response. Reconcile that
      // exact revision before retrying, including edits made during the request.
      if(uncertain){
        const server=withQuestions(await request(null,{known:state.id}));
        const prior=uncertain;
        uncertain=null;
        if(server.id!==state.id||!server.questions){
          notice.textContent='';apply(server);return;
        }
        if(server.version!==state.version){
          if(server.version!==state.version+1||JSON.stringify(server.answers)!==JSON.stringify(prior)){
            notice.textContent='Ответы изменились в другой вкладке. Загрузили последнюю версию.';
            apply(server);return;
          }
          state=server;syncAt=performance.now();
          if(commit!==null && verdict(commit)!==undefined){checkedNow();return}
        }
      }
      const fields={id:state.id,version:state.version,answers:values};
      if(!submitting&&state.questions)fields.known=state.id;
      if(commit!==null)fields.position=commit;
      const s=withQuestions(await request(submitting?'submit':commit!==null?'confirmAnswer':'save',fields));
      notice.textContent='';
      if(!s.questions||s.id!==state.id){apply(s);return}
      state=s;syncAt=performance.now();
      dirty=values.some((v,i)=>v!==answers[i]);
      if(commit!==null)checkedNow();
    }catch(e){
      if(window.PQ.ended)return;
      notice.textContent=e.message;
      if(e.status===409||e.status===403){dirty=false;finish=false;confirming=null;expired=true}
      else{
        retry=true;dirty=true;uncertain??=values;
        notice.textContent+=' Повторяем сохранение. Оставьте страницу открытой.';
      }
    }finally{
      busy=false;saved();
      if(expired)refresh();
      else if(retry)setTimeout(flush,2000);
      else if(dirty||finish||confirming!==null)flush();
    }
  }
  function tick(){
    if(!active())return;
    const t=left(),el=field('timer');
    el.textContent=clock(t);
    el.classList.toggle('pq-short',t<=60);
    if(t>0&&t<=2&&dirty)flush();
    if(!t&&!expired){expired=true;closePicture();saved();refresh()}
  }
  view.addEventListener('submit',e=>{
    e.preventDefault();
    if(e.target.id==='pq-join')lobby('join',{code:field('key').value.trim()});
  });
  view.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.event!==undefined&&joinable()){
      const event=invitations().find(q=>String(q.id)===b.dataset.event&&q.status==='waiting');
      if(event)lobby('joinEvent',{id:event.id});
      return;
    }
    if(b.id==='pq-dress'){dress();return}
    if(b.id==='pq-leave'){lobby('leave',{id:state.id});return}
    if(!active()||finish||expired||!left())return;
    if(confirming!==null)return;
    if(b.id==='pq-confirm'){
      captureText();
      if(answers[index]===null||verdict(index)!==undefined)return;
      confirming=index;generation++;clearTimeout(saveTimer);saved();flush();return;
    }
    if(b.id==='pq-picture'){expandPicture();return}
    if(b.dataset.option!==undefined){
      if(verdict(index)!==undefined)return;
      const value=Number(b.dataset.option);
      if(answers[index]===value)return;
      record(value);
      field('options').querySelectorAll('button').forEach((opt,i)=>opt.setAttribute('aria-pressed',String(i===value)));
    }else if(b.dataset.index!==undefined)jump(Number(b.dataset.index));
    else if(b.id==='pq-prev')jump(index-1);
    else if(b.id==='pq-next'&&index<state.total-1)jump(index+1);
    else if(b.id==='pq-submit'||b.id==='pq-next'){
      captureText();
      if(!confirm((count()<state.total?'Без ответа — '+(state.total-count())+' из '+state.total+'. ':'')+'Сдать квиз? После сдачи ответы изменить нельзя.'))return;
      finish=true;saved();flush();
    }
  });
  addEventListener('pq-ended',()=>{
    clearTimeout(saveTimer);generation++;state=null;uncertain=null;answers=[];
    confirming=null;dirty=false;finish=false;expired=false;
    closePicture();window.QuizCloset.close();
    title.textContent='Квиз';kicker.textContent='';root.classList.remove('pq-live');
  });
  addEventListener('beforeunload',e=>{if(active()&&(dirty||finish||confirming!==null)&&!expired){e.preventDefault();e.returnValue=''}});
  document.addEventListener('visibilitychange',()=>document.hidden?flush():refresh());
  addEventListener('pageshow',e=>{if(e.persisted)refresh()});
  addEventListener('online',refresh);
  setInterval(tick,250);
  setInterval(refresh,3000);
  refresh();
})();
