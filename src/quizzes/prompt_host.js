(() => {
  'use strict';
  const { request, escape: esc, clock } = window.PQ;
  const view = document.getElementById('pq-view');
  const notice = document.getElementById('pq-notice');
  const byId = id => document.getElementById('pq-' + id);
  const date = new Intl.DateTimeFormat('ru-RU', {
    timeZone: 'Europe/Moscow', day: '2-digit', month: '2-digit', year: '2-digit',
    hour: '2-digit', minute: '2-digit'
  });
  const labels = { waiting: 'Ожидание', running: 'Идёт квиз', closed: 'Завершён' };
  const audience = room => room.group || 'Только по коду';
  const status = room => room.status === 'closed' && !room.started ? 'Отменён' : labels[room.status];
  let state, syncedAt, selected, roomKey, rosterKey, fetching = false, saving = false, version = 0;
  const current = () => state.rooms.find(r => r.status !== 'closed');
  const picked = () => state.rooms.find(r => r.id === selected);

  let track=0;
  const music = createQuizMusic();

  function drawRoom(room) {
    const waiting = room.status === 'waiting', running = room.status === 'running';
    const when = date.format((room.started || room.created) * 1000);
    const details = waiting ? `
        <div class="pq-row">
          <div><div class="pq-muted">Код лобби</div><strong id="pq-pin" class="pq-code">${esc(room.code)}</strong></div>
          <button type="button" id="pq-copy" class="pq-soft">Скопировать код</button>
        </div>
        <span class="pq-muted">${room.group?'У группы «'+esc(room.group)+'» первая карточка в модулях — «Временное событие». Вход без кода. Передайте код, если хотите пригласить другие группы.':'Передайте код студентам, которых хотите пригласить.'} После старта вход закрывается.</span>
        <div class="pq-row">
          <button type="button" id="pq-start">Запустить квиз</button>
          <button type="button" id="pq-close" class="pq-danger">Закрыть лобби</button>
        </div>` : running ? `
        <div class="pq-row">
          <div><div class="pq-muted">Осталось</div><strong id="pq-remaining" class="pq-timer" role="timer"></strong></div>
          <button type="button" class="pq-danger" id="pq-close">Завершить досрочно</button>
        </div>
        <span class="pq-muted">По истечении времени сохранённые ответы будут оценены автоматически.</span>` :
      room.started ? '<strong id="pq-average" class="pq-success"></strong>' :
        '<span class="pq-muted">Лобби закрыто до запуска квиза.</span>';
    roomView.innerHTML = `
      <div class="pq-stack">
        <section class="pq-card pq-stack">
          <div class="pq-row">
            <strong>${esc(audience(room))}</strong>
            <span class="pq-muted">${when} МСК</span>
            <span class="pq-pill">${status(room)}</span>
          </div>
          <div><h2>${esc(room.title)}</h2><span class="pq-muted">${meta(room)}</span></div>
          ${details}
          ${!waiting&&!running&&room.started&&room.students.length?window.QuizStage.podium(room):''}
          ${waiting||running?'<div id="pq-music"></div>':''}
        </section>
        <section class="pq-card pq-stack">
          <div class="pq-row">
            <strong id="pq-total"></strong>
            <span id="pq-stats" class="pq-muted"></span>
          </div>
          <div class="pq-list" id="pq-roster"></div>
        </section>
      </div>`;
    if (waiting) {
      byId('copy').onclick = async event => {
        const button = event.currentTarget;
        try {
          await navigator.clipboard.writeText(room.code);
          button.textContent = 'Скопировано';
          setTimeout(() => { button.textContent = 'Скопировать код'; }, 2300);
        } catch {
          if (button.isConnected) notice.textContent = 'Скопируйте код вручную — ' + room.code;
        }
      };
      byId('start').onclick = () => send('start', { id: room.id });
    }
    if (waiting || running) byId('close').onclick = () => {
      const message = waiting
        ? 'Закрыть лобби без запуска? Войти по этому коду больше не получится.'
        : 'Завершить квиз для всех сейчас? В зачёт пойдут только сохранённые ответы.';
      if (window.confirm(message)) send('close', { id: room.id });
    };
  }

  function drawStudents(room) {
    const students = room.students;
    const key = JSON.stringify(students);
    if (key === rosterKey) return;
    rosterKey = key;
    const closed = room.status === 'closed', waiting = room.status === 'waiting';
    byId('total').textContent = 'Участники · ' + students.length;
    byId('stats').textContent = closed ? (room.started ? 'Место · Баллы · Время' : '') :
      waiting ? 'Обновляется автоматически' : 'Сдали работу · ' + students.filter(s => s.done).length + ' из ' + students.length;
    if (byId('average')) {
      const scores = students.map(s => s.score).filter(Number.isFinite);
      const mean = scores.reduce((sum, score) => sum + score, 0) / scores.length;
      byId('average').textContent = scores.length ?
        'Средний балл участников — ' + mean.toLocaleString('ru-RU', { maximumFractionDigits: 1 }) + ' из ' + room.total : 'Пока нет результатов';
    }
    if (waiting && students.length) {
      byId('roster').innerHTML = window.QuizStage.lobby(students);
      return;
    }
    byId('roster').innerHTML = students.length ? students.map(s => {
      const result = !room.started ? '' : closed ?
        (s.score == null ? 'Нет результата' : `${s.score} из ${room.total}`) :
        (s.done ? 'Работа сдана' : `Ответов · ${s.count} из ${room.total}`);
      const ranked = closed && room.started;
      const place = ranked ? `<span class="qs-position" data-place="${s.rank || 0}" aria-label="${s.rank ? s.rank + ' место' : 'Без места'}">${s.rank || '—'}</span>` : '';
      const duration = ranked ? `<span class="qs-duration">${s.rank ? esc(s.timeLabel) : 'Нет ответов'}${s.auto ? '<small>Автосдача</small>' : ''}</span>` : '';
      return `<div class="pq-person${ranked ? ' qs-standing' : ''}">
        ${place}
        <div class="qp-member"><span class="qp-mini" aria-hidden="true">${window.QuizArt.draw(s.look,"idle")}</span><div><strong>${esc(s.name)}</strong> <span class="pq-muted">${esc(s.group)}</span></div></div>
        <span class="${s.done || closed ? 'pq-success' : 'pq-muted'}">${result}</span>${duration}
      </div>`;
    }).join('') : `<span class="pq-muted">${waiting
      ? 'Ждём студентов. Как только они введут код, здесь появятся их имена и группы.'
      : 'В этом лобби не было участников.'}</span>`;
  }

  function tick() {
    music.checkClock();
    const timer = byId('remaining');
    if (!timer) return;
    const left = Math.max(0, Math.ceil(picked().ends - state.now - (performance.now() - syncedAt) / 1000));
    const text = clock(left);
    if (timer.textContent !== text) {
      timer.textContent = text;
      if (left === 0) { music.leave(); refresh(); }
    }
  }


  window.PQ.template = 'Название: Промпты и декомпозиция\nВремя: 5\n\n? Как указать модели, для кого писать инструкцию?\n- Попросить до 100 слов\n+ Назвать аудиторию и уровень её подготовки\n- Запросить список шагов\n! Аудитория помогает выбрать примеры и объяснить незнакомые термины.\n\n? Что лучше всего описывает декомпозицию задачи?\n+ Разбить задачу на связанные подзадачи с проверяемыми результатами\n- Сократить исходный запрос до одного слова\n- Повторить один и тот же запрос несколько раз\n\n? Какие детали помогают задать формат ответа?\n+ Названия столбцов таблицы\n- Время отправки запроса\n+ Пример готовой строки\n\n? Как называют разбиение задачи на подзадачи?\n= Декомпозиция\n= Декомпозиция задачи\n';
  let page='library',roomView,signature,quizId,backTo='library';
  const findQuiz=id=>state.quizzes.find(item=>item.id===id);
  const plural=n=>n%100>=11&&n%100<=14?'вопросов':n%10===1?'вопрос':n%10>=2&&n%10<=4?'вопроса':'вопросов';
  const meta=q=>q.total+' '+plural(q.total)+' · '+q.minutes+' мин';
  const back='<button type="button" class="pq-soft" data-action="home">← Мои квизы</button>';
  const btn=(text,action,id,cls='pq-soft')=>`<button type="button" class="${cls}" data-action="${action}" data-id="${id}">${text}</button>`;
  const position=()=>{if(view.getBoundingClientRect().top<0||view.getBoundingClientRect().top>innerHeight*.55)view.scrollIntoView({block:'start',behavior:'instant'})};
  function showLibrary(){
    music.leave();
    page='library';
    const key=JSON.stringify([state.quizzes,state.rooms.map(r=>[r.id,r.status])]);
    if(signature===key&&byId('new'))return;
    signature=key;
    const live=current();
    view.innerHTML=`<div class="pq-stack">
      <div class="pq-row pq-library-nav">
        <div class="pq-actions"><button id="pq-new" data-action="new">+ Создать квиз</button>
        <button id="pq-import" class="pq-soft" data-action="import">Импорт TXT</button></div>
        ${state.rooms.length?btn('Мои запуски','history',state.rooms[0].id):''}
      </div>
      ${live?`<div class="pq-card pq-row"><div><div class="pq-muted">${status(live)} · ${esc(audience(live))}</div><strong>${esc(live.title)}</strong></div>${btn('Вернуться в лобби','room',live.id,'')}</div>`:''}
      <section class="pq-stack" aria-label="Мои квизы">
      ${state.quizzes.map(item=>`<article class="pq-card pq-stack" data-quiz="${item.id}">
        <div class="pq-row"><span class="pq-muted">${meta(item)}</span>${item.id<=0?'<span class="pq-pill">Готовый вариант</span>':''}</div>
        <h2>${esc(item.title)}</h2>
        <div class="pq-actions">
        ${!live?btn('Открыть лобби','prepare',item.id,''):''}
        ${btn('Просмотр','preview',item.id)}
        ${btn(item.id<=0?'Создать копию':'Изменить','edit',item.id)}
        ${btn('Скачать TXT','export',item.id)}
        ${item.id>0?btn('Удалить','remove',item.id,'pq-danger'):''}
        </div></article>`).join('')}
      </section></div>`;
  }
  function prepare(id){
    music.leave();
    const item=findQuiz(id);
    if(!item||current()){showLibrary();notice.textContent=current()?'Завершите текущее лобби, чтобы открыть следующее.':'Квиз недоступен.';return}
    quizId=id;page='prepare';
    view.innerHTML=`<div class="pq-stack"><div>${back}</div>
      <section class="pq-card pq-stack">
      <span class="pq-muted">${meta(item)}</span><h2>${esc(item.title)}</h2>
      <label for="pq-group">Кому показать карточку квиза</label>
      <select id="pq-group" data-custom-select="native"><option value="">Выберите группу</option>
      <option value="*">Без карточки · вход только по коду</option>
      ${state.groups.map(g=>`<option value="${esc(g)}">${esc(g)}</option>`).join('')}</select>
      <div class="pq-muted">Группа увидит «Временное событие» в начале списка модулей и войдёт без кода. Студенты других групп смогут войти по коду до старта. Таймер включится после запуска. У каждого студента свой порядок вопросов и вариантов ответа.</div>
      <div><button id="pq-create" disabled data-action="launch">Создать лобби</button></div></section></div>`;
    byId('group').onchange=()=>byId('create').disabled=!byId('group').value;
    position();
  }
  function showRoom(id,gesture=false){
    const room=state.rooms.find(r=>r.id===id)||current()||state.rooms[0];
    if(!room){showLibrary();return}
    selected=room.id;page='room';
    const key=JSON.stringify([room.id,room.status,state.rooms.map(x=>[x.id,x.status])]);
    if(key!==roomKey||!byId('room')){
      roomKey=key;rosterKey=null;
      view.innerHTML=`<div class="pq-stack"><div class="pq-row">${back}
        ${btn('Вопросы и ответы','runPreview',room.id)}</div>
        ${state.rooms.length>1?`<label for="pq-history">Мои запуски</label>
          <select id="pq-history" data-custom-select="native">${state.rooms.map(r=>`<option value="${r.id}" ${r.id===room.id?'selected':''}>${esc(audience(r))} · ${date.format(r.created*1000)} · ${status(r)} · ${esc(r.title)} · №${r.id}</option>`).join('')}</select>`:''}
        <div id="pq-room"></div></div>`;
      if(byId('history'))byId('history').onchange=()=>showRoom(Number(byId('history').value),true);
      roomView=byId('room');drawRoom(room);
    }
    drawStudents(room);
    music.mount(room.status === 'running',gesture);
    if(byId('start'))byId('start').disabled=!room.students.length;
    tick();
  }
  function preview(item,run){
    music.leave();
    page='preview';
    view.innerHTML=`<div class="pq-stack"><div class="pq-row">${run?btn('← К запуску','room',selected):back}
      ${!run&&!current()?btn('Открыть лобби','prepare',item.id,''):''}</div>
      <div class="pq-card pq-stack pq-review"><h2>${esc(item.title)}</h2>
      <span class="pq-muted">${meta({...item,total:item.questions.length})}</span>
      <ol>${item.questions.map(q=>`<li><b>${window.PQ.formatted(q.text)}</b>
      <p class="pq-muted">${q.kind==='multi'?'Несколько верных вариантов':q.kind==='text'?'Ответ текстом · допустимые написания':'Один верный вариант'}</p>
      ${q.image?`<img class="pq-preview-photo" loading="lazy" alt="Иллюстрация к вопросу" src="${esc(q.image)}">`:''}
      ${q.kind==='text'?q.correct.map(value=>`<p class="pq-success">✓ ${esc(value)}</p>`).join(''):
        q.options.map((o,i)=>{const yes=q.kind==='multi'?q.correct.includes(i):q.correct===i;
          return `<p class="${yes?'pq-success':''}">${yes?'✓ ':''}${window.PQ.formatted(o,true)}</p>`}).join('')}
      ${q.why?`<p class="pq-muted">${esc(q.why)}</p>`:''}</li>`).join('')}</ol></div></div>`;
    position();
  }
  function edit(mode,quiz){
    music.leave();
    page='editor';
    if(quiz?.id<=0){
      mode='new';quiz={title:quiz.title,minutes:quiz.minutes,questions:quiz.questions};
    }
    window.QuizEditor.open(view,{mode,quiz,
      onCancel(){showLibrary();position();refresh()},
      async onSave(item,launch){
        const res=await request('saveQuiz',{quiz:item});
        state=res;syncedAt=performance.now();
        if(launch)prepare(res.savedId);else showLibrary();
        if(!current()||!launch)notice.textContent='Квиз сохранён.';
        position();
      }
    });
    position();
  }
  function apply(next){
    const wasLive=page==='room'&&state&&picked()?.status==='running';
    state=next;syncedAt=performance.now();
    if(page==='room')showRoom(selected);else if(page==='library')showLibrary();
    if(wasLive&&picked()?.status==='closed')focusPodium();
  }
  function focusPodium(){
    const result=view.querySelector('.qs-podium')||byId('average');
    if(result)requestAnimationFrame(()=>result.scrollIntoView({block:'center',behavior:'instant'}));
  }
  async function refresh(){
    if(fetching||saving||document.hidden||!['room','library'].includes(page))return;
    fetching=true;
    const at=version;
    try{
      const next=await request();
      if(at!==version)return;
      if(notice.dataset.poll){notice.textContent='';delete notice.dataset.poll}
      if(!state&&next.rooms.some(r=>r.status!=='closed'))page='room';
      apply(next);
    }catch(e){
      if(at===version&&!window.PQ.ended){music.leave();notice.dataset.poll='1';notice.textContent=e.message+' Повторяем подключение…'}
    }finally{fetching=false}
  }
  async function task(fn){
    if(saving)return;
    version++;saving=true;view.inert=true;
    notice.textContent='';delete notice.dataset.poll;
    try{await fn()}
    catch(e){if(window.PQ.ended)return;music.leave();notice.textContent=e.message;notice.scrollIntoView({block:'nearest'})}
    finally{saving=false;view.inert=false}
  }
  function send(action,fields){
    if(action==='create'||action==='start') music.prime(true);
    return task(async()=>{
      const next=await request(action,fields);
      if(action==='create'){page='room';selected=next.rooms[0].id}
      apply(next);
      if(action==='create')position();
    });
  }
  view.addEventListener('click',e=>{
    const b=e.target.closest('button[data-action]');
    if(!b||page==='editor'||saving)return;
    const action=b.dataset.action,id=Number(b.dataset.id);
    if(action==='launch'){
      const group=byId('group').value;
      if(group)send('create',{group:group==='*'?'':group,quizId,revision:findQuiz(quizId).revision});
      return;
    }
    if(action==='remove'){
      if(confirm('Удалить этот квиз из вашей библиотеки? Результаты проведённых запусков сохранятся.'))
        send('removeQuiz',{id,revision:findQuiz(id).revision});
      return;
    }
    if(action==='new'||action==='import'){version++;notice.textContent='';edit(action,null);return}
    task(async()=>{
      if(action==='home'){
        music.leave();state=await request();syncedAt=performance.now();
        showLibrary();position();return
      }
      if(action==='prepare'){prepare(id);return}
      if(action==='room'||action==='history'){
        if(state.rooms.some(room=>room.id===id&&room.status!=='closed'))music.prime(true);
        const returning=page==='preview';
        state=await request();syncedAt=performance.now();
        showRoom(id);position();
        if(returning&&picked()?.status==='closed')focusPodium();
        return
      }
      const result=await request(action==='runPreview'?'getRun':'getQuiz',{id});
      if(action==='preview'||action==='runPreview')preview(result.quiz,action==='runPreview');
      if(action==='edit')edit('edit',result.quiz);
      if(action==='export'){
        const link=document.createElement('a');
        link.href=URL.createObjectURL(new Blob(['\ufeff',result.txt],{type:'text/plain;charset=utf-8'}));
        link.download=result.quiz.title.replace(/[<>:"\/\\|?*]/g,'_').slice(0,100)+'.txt';
        link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
      }
    });
  });
  document.addEventListener('visibilitychange',()=>document.hidden?music.pause():refresh());
  addEventListener('pagehide',e=>e.persisted?music.pause():music.leave());
  addEventListener('pq-ended',()=>{version++;page='ended';state=null;music.leave()});
  addEventListener('pageshow',e=>{if(e.persisted)refresh()});
  setInterval(tick,500);
  setInterval(()=>{if(!state||current()||notice.dataset.poll)refresh()},3500);
  refresh();

  // This script is served only to hosts. The API scopes the list of runs
  // to the signed-in creator. Nothing audio-related goes into a room update.
  function createQuizMusic() {
    const Audio = window.AudioContext || window.webkitAudioContext;
    const pref = 'kab205.quiz.hostMusic.v1';
    let ctx, output, score, panel, live = false, volume = 34, muted = false;
    let paused = false, previousType, lastClock, lastTick, stalled = false;
    try {
      const saved = JSON.parse(localStorage.getItem(pref));
      if (saved && Number.isInteger(saved.volume) && saved.volume > 0 && saved.volume <= 100) {
        volume = saved.volume;
        muted = saved.muted === true;
      }
    } catch {}
    function save() {
      try { localStorage.setItem(pref, JSON.stringify({volume, muted})); } catch {}
    }
    function paint() {
      if (!panel?.isConnected) return;
      const playing = isPlaying();
      const button = byId('music-toggle');
      button.setAttribute('aria-pressed', String(playing));
      button.title = playing ? 'Выключить музыку' : 'Включить музыку';
      byId('music-status').textContent = playing ? 'Только у вас' : muted ? 'Выключена' : 'Нажмите для звука';
      const value = muted ? 0 : volume;
      const slider = byId('volume');
      slider.value = value;
      slider.setAttribute('aria-valuetext', value + '%');
      byId('percent').textContent = value + '%';
    }
    function isPlaying() {
      return !!score && !paused && !muted && !stalled && ctx?.state === 'running';
    }
    function playbackSession(enable) {
      // Prefer the browser's media output for music and release it on exit.
      try {
        const session = navigator.audioSession;
        if (!session) return;
        if (enable && previousType === undefined) {
          previousType = session.type;
          session.type = 'playback';
        } else if (!enable && previousType !== undefined) {
          if (session.type === 'playback') session.type = previousType;
          previousType = undefined;
        }
      } catch {}
    }
    function silence() {
      score?.stop();
      if (ctx) {
        ctx.onstatechange = null;
        ctx.close().catch(() => {});
      }
      ctx = output = score = null;
      stalled = false;
      playbackSession(false);
    }
    function setLevel() {
      const level = (live ? .68 : 1) * volume / 100;
      output.gain.setTargetAtTime(level, ctx.currentTime, live ? .25 : .12);
    }
    function syncSound() {
      if (!panel?.isConnected || document.hidden || paused || muted || !ctx) return;
      lastTick = performance.now();
      lastClock = ctx.currentTime;
      if (ctx.state === 'running' && !score) {
        playbackSession(true);
        try {
          output = ctx.createGain();
          output.gain.value = 0;
          output.connect(ctx.destination);
          score = quizScore(ctx, output);
          score.mode(live);
          setLevel();
          score.start();
        } catch { silence(); }
      }
      paint();
    }
    // Mobile browsers need the first start/resume in the actual user gesture.
    // The short silent buffer unlocks playback before the lobby request resolves.
    function prime(gesture = false) {
      if (muted || document.hidden || !Audio) return;
      const wasPaused = paused;
      paused = false;
      try {
        if (ctx && (ctx.state === 'closed' || stalled)) silence();
        if (gesture) playbackSession(true);
        if (!ctx) {
          ctx = new Audio();
          ctx.onstatechange = syncSound;
        }
        const current = ctx;
        if (gesture && (!score || current.state !== 'running')) {
          const unlock = current.createBufferSource();
          unlock.buffer = current.createBuffer(1, 1, current.sampleRate);
          unlock.connect(current.destination);
          unlock.onended = () => unlock.disconnect();
          unlock.start(0);
        }
        if (wasPaused || current.state !== 'running' || (gesture && !score)) {
          current.resume().then(() => {
            if (ctx === current) syncSound();
          }, () => {
            if (ctx === current) { playbackSession(false); paint(); }
          });
        }
        syncSound();
      } catch { silence(); paint(); }
    }
    function pause() {
      if (!ctx || paused) return;
      paused = true;
      if (output) {
        output.gain.cancelScheduledValues(ctx.currentTime);
        output.gain.value = 0;
      }
      ctx.suspend().catch(() => {});
      playbackSession(false);
      paint();
    }
    // A mobile audio interruption can leave state "running" with a frozen clock.
    function checkClock() {
      if (!isPlaying() || document.hidden || !panel?.isConnected) return;
      if (ctx.currentTime !== lastClock) {
        lastTick = performance.now();
        lastClock = ctx.currentTime;
      } else if (performance.now() - lastTick > 1800) {
        stalled = true;
        paint();
      }
    }
    view.addEventListener('click', e => {
      if (!e.isTrusted || !panel?.isConnected || muted || isPlaying()) return;
      if (e.target.closest('#pq-music, [data-action], #pq-close, #pq-start')) return;
      prime(true);
    }, true);
    window.addEventListener('focus', () => {
      if (panel?.isConnected && !paused && !document.hidden && !isPlaying()) prime();
    });
    function change(value) {
      muted = value === 0;
      if (!muted) volume = value;
      save();
      if (muted) silence();
      else if (isPlaying()) setLevel();
      else prime(true);
      paint();
    }
    function leave() {
      if (panel?.isConnected) panel.replaceChildren();
      panel = null;
      silence();
    }
    function mount(running, gesture) {
      const node = byId('music');
      if (!node || !Audio) return leave();
      if (document.hidden) return pause();
      if (node === panel) {
        if (paused || ctx?.state === 'interrupted') {
          if (score) { playbackSession(true); setLevel(); }
          prime(gesture);
        }
        return;
      }
      panel = node;
      live = running;
      panel.innerHTML = `
        <button type="button" id="pq-music-toggle" aria-label="Фоновая музыка только для ведущего" aria-pressed="false">
          <span class="pq-music-icon" aria-hidden="true">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 18V5l12-2v13M9 9l12-2"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/><ellipse cx="18" cy="16" rx="3" ry="2.5"/>
            </svg><i></i><i></i><i></i><i></i>
          </span>
          <span>Музыка<small id="pq-music-status"></small></span>
        </button>
        <input id="pq-volume" type="range" min="0" max="100" step="1" aria-label="Громкость музыки ведущего">
        <span id="pq-percent" aria-hidden="true"></span>`;
      const nextSong=document.createElement('button');
      nextSong.type='button';nextSong.dataset.nextSong='1';
      nextSong.title='Следующая композиция';
      nextSong.style='grid-column:1/-1;width:100%;padding:6px;border-radius:12px;font-size:13px';
      panel.append(nextSong);

      const title=()=>nextSong.textContent=['Тёплый вечер','Лёгкий бриз','После пар','Огни города'][track]+'  ▷▷';
      nextSong.onclick=()=>{track=(track+1)%4;title()};
      title();
      byId('music-toggle').onclick = () => change(isPlaying() ? 0 : volume);
      byId('volume').oninput = e => change(Number(e.target.value));
      if (score) {
        score.mode(live);
        setLevel();
      }
      if (!isPlaying()) prime(gesture);
      paint();
    }
    return {prime, mount, leave, pause, checkClock};
  }

  // Original 96 BPM instrumental. Schedule by the audio clock, independently
  // of room polling, DOM changes and the countdown.

  function quizScore(ctx, out) {
    const beat=60/96, bar=4*beat, tau=2*Math.PI;
    const mix=ctx.createGain(), lead=ctx.createGain();
    const delay=ctx.createDelay(1), echo=ctx.createGain(), soften=ctx.createBiquadFilter();
    delay.delayTime.value=beat*.75;
    soften.frequency.value=2750;
    echo.gain.value=.29;
    lead.connect(mix);
    lead.connect(delay); delay.connect(soften); soften.connect(echo);
    echo.connect(mix);
    echo.connect(delay);
    mix.connect(out);

    // Small, reusable voices. The stereo pad has two slightly detuned layers.
    const cache=new Map();
    function sound(kind,note) {
      const key=kind+note;
      if(cache.has(key))return cache.get(key);
      const rate=24000;
      const length={pad:3.32,bass:.31,pluck:.82,shine:1.85,kick:.42,snare:.36,hat:.105}[kind];
      const buffer=ctx.createBuffer(kind==='pad'?2:1,Math.ceil(length*rate),rate);
      const f=440*2**((note-69)/12), sin=Math.sin, exp=Math.exp;
      for(let side=0;side<buffer.numberOfChannels;side++){
        const a=buffer.getChannelData(side);
        let prev=0, filtered=0;
        for(let i=0;i<a.length;i++){
          const t=i/rate, ph=tau*f*t;
          let v;
          if(kind==='pad'){
            const p=ph*(side?1.0019:.9981),lfo=.04*sin(4*t+side);
            const swell=(1-exp(-10*t))*Math.min(1,(length-t)/.86);
            const pulse=1-.23*exp(-8*(t%beat));
            v=(sin(p+lfo)+.57*sin(ph*1.0036-lfo)+.29*sin(2*p)+.16*sin(3*ph)+.07*sin(4*p))*swell*pulse;
          }else if(kind==='bass'){
            v=(sin(ph)+.39*sin(2*ph)+.2*sin(3*ph)+.08*sin(4*ph))*(1-exp(-190*t))*exp(-6*t);
          }else if(kind==='pluck'){
            v=(sin(ph+.55*exp(-14*t)*sin(2*ph))+.22*sin(2*ph)+.07*sin(3*ph))*(1-exp(-200*t))*exp(-6.2*t);
          }else if(kind==='shine'){
            const vib=.09*sin(29*t);
            v=(sin(ph+vib)+.52*sin(ph*.996+vib)+.26*sin(2*ph)+.15*sin(3*ph)*exp(-4*t))*(1-exp(-34*t))*exp(-2.25*t);
          }else if(kind==='kick'){
            v=sin(tau*(53*t+2.8*(1-exp(-51*t))))*(1-exp(-1200*t))*exp(-12*t);
          }else{
            const noise=Math.random()*2-1;
            filtered+=.45*(noise-filtered);
            v=kind==='hat'?(noise-prev)*exp(-43*t):
              (.39*sin(tau*182*t)*exp(-24*t)+filtered*exp(-12*t))*(1-exp(-420*t));
            prev=noise;
          }
          a[i]=v*Math.min(1,(length-t)/.035);
        }
      }
      cache.set(key,buffer);
      return buffer;
    }

    const chords=[
      [38,53,57,60,64], [34,53,57,62,65], [41,53,57,60,67], [36,52,55,60,62],
      [31,50,53,58,65], [33,52,55,60,64], [34,50,53,57,60], [36,50,55,60,64]
    ];
    const sequence=[0,1,2,3,0,1,5,3,4,1,2,3,4,5,6,7];
    // Phrases leave space for the presenter's voice. Beat offsets, MIDI notes.
    const melody=[
      [[.5,69],[1.25,72],[2,76],[3.5,74]], [[.25,69],[2,65],[2.75,67],[3.5,69]],
      [[1,72],[1.75,69],[2.5,67]], [[.75,64],[2,67]],
      [[.5,65],[1,69],[2.5,72],[3.25,74]], [[.25,72],[1.75,69],[3,65]],
      [[0,64],[.75,67],[2,69]], [[.5,67],[1.5,64],[2.75,62]],
      [[0,70],[1.5,69],[2,67],[3,65]], [[.75,65],[1.5,69],[2.5,74]],
      [[0,72],[1.5,69],[2.5,67],[3,69]], [[.75,67],[2,64]],
      [[.5,62],[1.5,65],[2.25,67]], [[0,69],[1.5,72],[2.75,76]],
      [[.5,74],[1.25,69],[2,65]], [[1,67],[2.5,64],[3.5,60]]
    ];
    function schedule(index,start) {
      if(index && index%32===0) {
        const button=byId('music')?.querySelector('[data-next-song]');
        if(button)button.click();
      }
      const section=Math.floor(index/8)%8;
      const pattern=(index+[0,4,10,6][track||0]+(section===3||section===6?8:0))%16;
      const [root,...notes]=chords[sequence[pattern]];
      const sparse=section===2||section===6;
      function play(kind,note,at,level,bus=mix){
        const source=ctx.createBufferSource(),amp=ctx.createGain();
        source.buffer=sound(kind,note);
        source.playbackRate.value=2**([0,3,-2,5][track||0]/12);
        if(track===1&&kind==='shine')at=at*.85;
        if(track===2&&kind==='shine')at=3.5-at;
        amp.gain.value=level;
        source.connect(amp); amp.connect(bus);
        source.start(start+at*beat);
      }
      notes.forEach((n,i)=>play('pad',n,.009*i,.043));
      const arpeggio=track===3?[3,1,2,0,2,0,1,3]:section%2?[1,3,2,0,1,2,3,2]:[0,2,3,1,2,1,3,2];
      for(let i=0;i<8;i++){
        const at=i/2;
        if(!sparse||i%2===0)play('bass',root+((i===3||i===7)?12:0),at,i%2 ? .115 : .15);
        if(i%2||!sparse)play('pluck',notes[arpeggio[i]]+12,at+.012,i%2 ? .049 : .028,lead);
        if(i%2 && section!==6)play('hat',0,at,.028);
      }
      if(section!==6){
        for(const at of (sparse?[0,2]:[0,1,2,3]))play('kick',0,at,.26);
        if(!sparse)for(const at of [1,3])play('snare',0,at+.016,.135);
      }
      if(![2,5].includes(section)){
        for(const [at,n] of melody[pattern])play('shine',n,at,.083,lead);
      }
    }
    let next=ctx.currentTime+.14,index=0,timer;
    function queue(){
      if(ctx.state!=='running')return;
      const now=ctx.currentTime;
      if(next<now)next=now+.08;
      while(next<now+.55){schedule(index++,next);next+=bar}
    }
    return {
      start(){if(!timer){queue();timer=setInterval(queue,160)}},
      stop(){clearInterval(timer);timer=0},
      mode(running){lead.gain.setTargetAtTime(running ? .58 : 1,ctx.currentTime,.48)}
    };
  }
})();
