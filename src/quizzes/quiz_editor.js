(() => {
  'use strict';
  const IMAGE_LIMIT = 400*1024, TXT_LIMIT = 512*1024, TOTAL_LIMIT = 3*1024*1024;
  const bytes = value => new Blob([value]).size;
  const picture = value => typeof value==='string' && value.length<=Math.ceil(IMAGE_LIMIT/3)*4+24 &&
    /^data:image\/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(value);
  // Keep draft answers for each format when the author experiments with the type.
  function draft(q={}) {
    const kind=q.kind || 'single';
    return {
      text:q.text || '', why:q.why || '', kind, image:picture(q.image)?q.image:'',
      options:kind==='text'?null:[...(q.options || ['',''])],
      single:kind==='single'?(q.correct ?? -1):null,
      multi:kind==='multi'?[...q.correct]:null,
      accepted:kind==='text'?[...q.correct]:null
    };
  }
  function changeKind(q,kind) {
    if (kind==='text' && !q.accepted) {
      const chosen=q.kind==='multi'?q.multi:[q.single];
      const texts=chosen.map(i=>q.options[i]?.replaceAll('↵',' ')).filter(s=>s?.trim() && s.length<=300);
      q.accepted=texts.length?texts:[''];
    }
    if (kind!=='text' && !q.options) {
      q.options=q.accepted.slice(0,6).map(s=>s.replaceAll('\n','↵'));
      while(q.options.length<2)q.options.push('');
      q.single=q.options[0].trim()?0:-1;
      q.multi=q.options.flatMap((s,i)=>s.trim()?[i]:[]);
    }
    if (kind==='multi' && q.multi===null)q.multi=q.single>=0?[q.single]:[];
    if (kind==='single' && q.single===null)q.single=q.multi?.[0] ?? -1;
    q.kind=kind;
  }
  const answers = q => q.kind==='text'?q.accepted:q.options;
  const limit = q => q.kind==='text'?8:6;
  function asDataURL(file) {
    return new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result);
      reader.onerror=()=>reject(new Error('Не удалось прочитать файл. Выберите другое изображение.'));
      reader.readAsDataURL(file);
    });
  }
  async function compress(file) {
    if(!file.size || file.size>10*1024*1024)throw new Error('Выберите непустое изображение до 10 МиБ.');
    const head=new Uint8Array(await file.slice(0,12).arrayBuffer());
    const starts=(...values)=>values.every((value,i)=>head[i]===value);
    const png=starts(137,80,78,71,13,10,26,10);
    const mime=png?'image/png':starts(255,216,255)?'image/jpeg':
      /^RIFF....WEBP$/s.test(String.fromCharCode(...head))?'image/webp':'';
    if(!mime || file.type && mime!==file.type)throw new Error('Подойдут фотографии JPEG, PNG и WebP. Выберите файл одного из этих форматов.');
    const image=new Image();
    image.src=await asDataURL(file.slice(0,file.size,mime));
    try {await image.decode()}
    catch {throw new Error('Не удалось открыть изображение. Попробуйте другую фотографию.')}
    const canvas=document.createElement('canvas'), ctx=canvas.getContext('2d');
    const encode=(type,quality)=>new Promise(resolve=>canvas.toBlob(resolve,type,quality));
    const side=Math.max(image.naturalWidth,image.naturalHeight);
    for(const bound of [1600,1280,960,640]){
      const scale=Math.min(1,bound/side);
      canvas.width=Math.max(1,Math.round(image.naturalWidth*scale));
      canvas.height=Math.max(1,Math.round(image.naturalHeight*scale));
      ctx.imageSmoothingQuality='high';
      if(png && bound===1600){
        ctx.drawImage(image,0,0,canvas.width,canvas.height);
        const lossless=await encode('image/png');
        if(lossless?.size && lossless.size<=IMAGE_LIMIT)return asDataURL(lossless);
      }
      ctx.fillStyle='#fff';
      ctx.fillRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(image,0,0,canvas.width,canvas.height);
      for(const quality of [.9,.8,.67,.54]){
        const jpeg=await encode('image/jpeg',quality);
        if(jpeg?.size && jpeg.size<=IMAGE_LIMIT)return asDataURL(jpeg);
      }
    }
    throw new Error('Не удалось уменьшить изображение до 400 КиБ. Выберите файл меньшего размера.');
  }
  const normalized = text => text.normalize('NFC').trim().replace(/\s+/g,' ').toLocaleLowerCase('ru');
  const icons = {
    up:'M12 20V4m-7 7 7-7 7 7', down:'M12 4v16m-7-7 7 7 7-7',
    remove:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
    cross:'M6 6l12 12M6 18 18 6', add:'M12 4v16M4 12h16',
    duplicate:'M9 9h12v12H9zM15 6V3H3v12h3',
    image:'M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1ZM3 17l5-5 4 4 5-6 4 5M10 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
    single:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
    multi:'M8 12l3 3 5-6M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Z',
    text:'M4 8V5h16v3M12 5v14M8 19h8',
    file:'M12 16V3M7 8l5-5 5 5M4 14v6h16v-6',
    download:'M12 3v13M7 11l5 5 5-5M4 16v5h16v-5'
  };
  const icon = key => `<svg viewBox="0 0 24 24" aria-hidden="true" width="19" height="19" stroke="currentColor" stroke-width="1.9" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[key]}"></path></svg>`;
  const tool = (id,name,key) => `<button type="button" id="qe-${id}" class="pq-soft qe-icon" title="${name}" aria-label="${name}">${icon(key)}</button>`;
  const observers = new WeakMap();

  function open(container, {mode,quiz,onSave,onCancel}) {
    observers.get(container)?.abort();
    const observer = new AbortController();
    observers.set(container,observer);
    const root = document.createElement('section');
    root.className = 'qe pq-stack';
    root.setAttribute('aria-label','Редактор квиза');
    container.replaceChildren(root);
    const el = name => root.querySelector('#qe-'+name);
    let changed = false, busy = false, index = 0, items;
    const error = document.createElement('div');
    error.id = 'qe-error';
    error.setAttribute('role','alert');
    error.hidden = true;

    function clearError() {
      if (!error.hidden) {
        error.hidden = true;
        error.textContent = '';
        root.querySelectorAll('[aria-invalid]').forEach(x=>x.removeAttribute('aria-invalid'));
      }
    }
    function focus(node) {
      node.focus({preventScroll:true});
      node.scrollIntoView({block:'center',behavior:'instant'});
    }
    function fail(message,field) {
      clearError();
      const target = field.closest('.qe-field,.qe-answers,.qe-actions,.qe-media') || field;
      target.before(error);
      error.textContent = message;
      error.hidden = false;
      field.setAttribute('aria-invalid','true');
      focus(field);
      if (error.getBoundingClientRect().top < 0) error.scrollIntoView({block:'start'});
    }
    function mark() {
      clearError();
      changed = true;
    }
    function lock(value) {
      busy = value;
      root.inert = value;
      root.setAttribute('aria-busy',String(value));
    }
    function header(title) {
      return `<div class="pq-row"><h2>${title}</h2><button type="button" class="pq-soft" id="qe-cancel">Отмена</button></div>`;
    }
    function bindCancel() {
      el('cancel').onclick = () => {
        if (busy || (changed && !confirm('Закрыть редактор и потерять несохранённые изменения?'))) return;
        observer.abort();
        onCancel();
      };
    }
    window.addEventListener('beforeunload', event => {
      if (!changed || root.closest('[hidden]') || !root.isConnected) return;
      event.preventDefault();
      event.returnValue = '';
    },{signal:observer.signal});

    function showImport() {
      root.innerHTML = header('Импорт из TXT') + `
        <section class="pq-card pq-stack">
          <div class="pq-row">
            <button type="button" class="pq-soft" id="qe-pick">${icon('file')} Выбрать файл</button>
            <input type="file" id="qe-file" hidden accept=".txt,text/plain">
            <button type="button" class="pq-soft" id="qe-template">${icon('download')} Скачать пример</button>
          </div>
          <span class="pq-muted" id="qe-filename" role="status">TXT в UTF-8 или Windows-1251</span>
          <div class="qe-field">
            <label for="qe-source">Текст сценария</label>
            <textarea id="qe-source" rows="10" wrap="soft" spellcheck="false" aria-describedby="qe-format"></textarea>
          </div>
          <div class="qe-format" id="qe-format">
            <span><b>?</b> Вопрос</span><span><b>+</b> Верный вариант</span>
            <span><b>-</b> Другой вариант</span><span><b>=</b> Ответ текстом</span>
            <span><b>@</b> Изображение</span><span><b>!</b> Пояснение</span>
            <p>Начинайте каждую строку со знака и пробела. Если правильных вариантов несколько, отметьте каждый знаком «+». Для ответа текстом перечислите допустимые написания со знаком «=» без вариантов «+» и «-».</p>
            <p>После вопроса можно добавить строку «@ data:image/…» из выгрузки или выбрать фото после проверки. До 512 КиБ текста и до 3 МиБ вместе с изображениями.</p>
          </div>
          <div class="pq-row qe-actions">
            <span class="pq-muted">После проверки можно изменить вопросы и время.</span>
            <button type="button" id="qe-parse">Проверить сценарий</button>
          </div>
        </section>`;
      bindCancel();
      const source = el('source'), input = el('file'), filename = el('filename');
      const sample = window.PQ.template;
      source.placeholder = sample;
      source.oninput = () => { mark(); filename.textContent='Сценарий из текстового поля'; };
      el('pick').onclick = () => input.click();
      input.onchange = async () => {
        const file = input.files[0];
        input.value = '';
        if (!file || busy) return;
        if (!/\.txt$/i.test(file.name)) return fail('Выберите файл с расширением .txt.',source);
        if (!file.size || file.size>TOTAL_LIMIT) return fail('Выберите непустой файл до 3 МиБ.',source);
        if (source.value.trim() && !confirm('Заменить текст сценария содержимым файла?')) return;
        lock(true);
        try {
          const bytes = await file.arrayBuffer();
          let text;
          try {text = new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
          catch {text = new TextDecoder('windows-1251',{fatal:true}).decode(bytes)}
          if (!text.trim() || text.includes('\0')) throw new Error();
          mark();
          source.value = text;
          filename.textContent = file.name;
        } catch {
          fail('Не удалось прочитать текст. Сохраните сценарий как TXT в UTF-8.',source);
        } finally {lock(false)}
      };
      el('template').onclick = () => {
        const file = new Blob(['\uFEFF',sample],{type:'text/plain;charset=utf-8'});
        const link = document.createElement('a');
        link.href = URL.createObjectURL(file);
        link.download = 'Пример квиза.txt';
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),30000);
      };
      el('parse').onclick = async () => {
        if (busy) return;
        const text = source.value.replace(/^\uFEFF/,'');
        if (!text.trim()) return fail('Выберите TXT или вставьте текст сценария.',source);
        if (bytes(text)>TOTAL_LIMIT) return fail('Сценарий с изображениями должен помещаться в 3 МиБ.',source);
        if (bytes(text.replace(/^[ \t\u00a0]*@[^\r\n]*(?:\r\n?|\n|$)/gm,''))>TXT_LIMIT)
          return fail('Сократите текст без изображений до 512 КиБ в UTF-8.',source);
        clearError();
        lock(true);
        el('parse').textContent='Проверяем…';
        try {
          const result = await window.PQ.request('parse',{text});
          lock(false);
          mark();
          showEditor(result.quiz);
        } catch (e) {
          lock(false);
          el('parse').textContent='Проверить сценарий';
          fail(e.message,source);
        }
      };
    }

    function showEditor(model) {
      items = model ? model.questions.map(draft) : [draft()];
      root.innerHTML = header(({new:'Новый квиз',edit:'Редактирование квиза',import:'Проверка квиза'})[mode]) + `
        <section class="pq-card qe-head">
          <div class="qe-field">
            <label for="qe-title">Название квиза</label>
            <input type="text" id="qe-title" maxlength="160" autocomplete="off" placeholder="Например, основы Python" required>
          </div>
          <div class="qe-field">
            <label for="qe-minutes">Время, мин</label>
            <input type="number" min="1" max="180" inputmode="numeric" id="qe-minutes" required>
          </div>
        </section>
        <div class="qe-body">
          <div class="qe-sidebar">
            <nav aria-label="Вопросы квиза" id="qe-outline"></nav>
            <button type="button" class="pq-soft" id="qe-add">${icon('add')} Добавить вопрос</button>
          </div>
          <section class="pq-card pq-stack" id="qe-question">
            <div class="pq-row qe-tools">
              <strong id="qe-number" tabindex="-1" aria-live="polite"></strong>
              <div class="qe-inline">
                ${tool('up','Переместить вопрос выше','up')}
                ${tool('down','Переместить вопрос ниже','down')}
                ${tool('duplicate','Дублировать вопрос','duplicate')}
                ${tool('remove','Удалить вопрос','remove')}
              </div>
            </div>
            <div class="qe-field">
              <label for="qe-text">Вопрос</label>
              <textarea id="qe-text" rows="2" maxlength="900" placeholder="Введите формулировку" required></textarea>
            </div>
            <div class="qe-media">
              <img id="qe-image-preview" alt="Иллюстрация к вопросу" hidden>
              <input type="file" id="qe-image-file" hidden accept="image/png,image/jpeg,image/webp">
              <div class="qe-image-tools">
                <button type="button" id="qe-pick-image" class="pq-soft" aria-describedby="qe-image-note">${icon('image')} <span>Добавить изображение</span></button>
                <button type="button" id="qe-remove-image" class="pq-soft" hidden>${icon('cross')} Убрать</button>
                <span class="pq-muted" id="qe-image-note" role="status"></span>
              </div>
            </div>
            <div class="qe-types" role="group" aria-label="Тип ответа">
              <button type="button" id="qe-kind-single" class="pq-soft" data-kind="single">${icon('single')} Один вариант</button>
              <button type="button" id="qe-kind-multi" class="pq-soft" data-kind="multi">${icon('multi')} Несколько вариантов</button>
              <button type="button" id="qe-kind-text" class="pq-soft" data-kind="text">${icon('text')} Ответ текстом</button>
            </div>
            <div class="qe-answers" role="group" aria-labelledby="qe-label">
              <span id="qe-label">Отметьте один верный ответ</span>
              <span id="qe-hint" class="pq-muted"></span>
              <div id="qe-options"></div>
              <button type="button" class="pq-soft" id="qe-add-option">${icon('add')} <span>Вариант ответа</span></button>
            </div>
            <div class="qe-field">
              <label for="qe-why">Пояснение <span class="pq-muted">· необязательно</span></label>
              <textarea id="qe-why" maxlength="900" rows="2" placeholder="Почему этот ответ верный?"></textarea>
            </div>
            <div class="pq-row qe-travel">
              <button type="button" class="pq-soft" id="qe-prev">← Назад</button>
              <button type="button" class="pq-soft" id="qe-next">Далее →</button>
            </div>
          </section>
        </div>
        <div class="qe-actions">
          <button type="button" class="pq-soft" id="qe-save">Сохранить</button>
          <button type="button" id="qe-launch">Сохранить и открыть лобби</button>
        </div>`;
      bindCancel();
      el('title').value=model?.title || '';
      el('minutes').value=model?.minutes ?? 15;
      el('title').oninput=el('minutes').oninput=mark;
      el('text').oninput = e => {
        mark();items[index].text=e.target.value.replaceAll('\n','↵');
        labelItem(el('outline').children[index],index);
        fit(e.target);
      };
      el('why').oninput = e => {mark();items[index].why=e.target.value;fit(e.target)};
      root.querySelectorAll('.qe-types button').forEach(button=>{
        button.onclick=()=>{
          const q=items[index], kind=button.dataset.kind;
          if(q.kind===kind)return;
          mark();changeKind(q,kind);showOptions(q);
        };
      });
      const fileInput=el('image-file');
      el('pick-image').onclick=()=>fileInput.click();
      fileInput.onchange=async ()=>{
        const file=fileInput.files[0],q=items[index];
        fileInput.value='';
        if(!file || busy)return;
        clearError();
        lock(true);
        el('image-note').textContent='Готовим изображение…';
        let issue='';
        try {
          const image=await compress(file);
          if(!picture(image))throw new Error('Не удалось подготовить изображение. Попробуйте другой файл.');
          if(scenarioSize(q,image).total>TOTAL_LIMIT)throw new Error('С этой картинкой квиз превысит 3 МиБ. Уменьшите её или уберите другую.');
          q.image=image;
          mark();
        } catch(e) {
          issue=e.message || 'Не удалось добавить изображение.';
        } finally {
          lock(false);
          showImage(items[index]);
          if(issue)fail(issue,el('pick-image'));
        }
      };
      el('remove-image').onclick=()=>{
        mark();items[index].image='';showImage(items[index]);el('pick-image').focus();
      };
      el('prev').onclick = () => showQuestion(index-1,true);
      el('next').onclick = () => showQuestion(index+1,true);
      el('up').onclick = () => move(-1);
      el('down').onclick = () => move(1);
      el('add').onclick = () => {
        if (items.length>=60) return;
        items.push(draft());mark();showQuestion(items.length-1,true);
        el('text').focus({preventScroll:true});
      };
      el('duplicate').onclick = () => {
        if (items.length>=60)return;
        const q=items[index];
        items.splice(index+1,0,{...q,options:q.options?.slice() ?? null,
          accepted:q.accepted?.slice() ?? null,multi:q.multi?.slice() ?? null});
        mark();showQuestion(index+1,true);
        el('text').focus({preventScroll:true});
        el('text').select();
      };
      el('remove').onclick = () => {
        if (items.length===1 || !confirm('Удалить вопрос №'+(index+1)+' и все его варианты?')) return;
        mark();items.splice(index,1);showQuestion(Math.min(index,items.length-1),true);
      };
      el('add-option').onclick = () => {
        const q=items[index], values=answers(q);
        if(values.length>=limit(q))return;
        mark();values.push('');showOptions(q);
        el('option-'+(values.length-1)).focus();
      };
      el('save').onclick = () => save(false);
      el('launch').onclick = () => save(true);
      showQuestion(0);
      root.scrollIntoView({block:'start',behavior:'instant'});
    }

    function fit(node) {
      node.style.height='auto';
      node.style.height=(node.scrollHeight+2)+'px';
    }
    function move(delta) {
      const to=index+delta;
      if(to<0 || to>=items.length)return;
      mark();
      [items[to],items[index]]=[items[index],items[to]];
      showQuestion(to,true);
    }
    function labelItem(button,i) {
      const label=items[i].text.trim() || 'Новый вопрос';
      button.title=label;
      button.setAttribute('aria-label','Вопрос '+(i+1)+'. '+label);
      button.lastElementChild.textContent=label;
    }
    function showQuestion(n,scroll=false) {
      if (n<0 || n>=items.length) return;
      clearError();
      index=n;
      const q=items[n], outline=el('outline');
      outline.replaceChildren(...items.map((item,i)=>{
        const b=document.createElement('button');
        b.type='button';
        b.className='pq-soft';
        b.innerHTML='<b>'+(i+1)+'</b><span></span>';
        labelItem(b,i);
        if(i===index)b.setAttribute('aria-current','step');
        b.onclick=()=>showQuestion(i,true);
        return b;
      }));
      el('number').textContent='Вопрос '+(n+1)+' из '+items.length;
      el('up').disabled=el('prev').disabled=n===0;
      el('down').disabled=el('next').disabled=n===items.length-1;
      el('remove').disabled=items.length===1;
      el('add').disabled=el('duplicate').disabled=items.length>=60;
      el('text').value=q.text.replaceAll('↵','\n');
      el('why').value=q.why;
      showImage(q);
      showOptions(q);
      requestAnimationFrame(()=>{
        if(!root.isConnected || items[index]!==q)return;
        root.querySelectorAll('textarea').forEach(fit);
        const selected=outline.children[index];
        outline.scrollTop=selected.offsetTop-(outline.clientHeight-selected.offsetHeight)/2;
        outline.scrollLeft=selected.offsetLeft-(outline.clientWidth-selected.offsetWidth)/2;
      });
      if (scroll) {
        el('number').focus({preventScroll:true});
        el('question').scrollIntoView({block:'start',behavior:'instant'});
      }
    }
    function showImage(q) {
      const preview=el('image-preview'), has=!!q.image;
      if(has)preview.src=q.image;
      else preview.removeAttribute('src');
      preview.hidden=el('remove-image').hidden=!has;
      el('pick-image').querySelector('span').textContent=has?'Заменить':'Добавить изображение';
      el('image-note').textContent=has?
        'Изображение · '+Math.ceil((q.image.length-q.image.indexOf(',')-1)*.75/1024)+' КиБ':
        'JPEG, PNG или WebP до 10 МиБ. Сожмём автоматически.';
    }
    function showOptions(q) {
      const list=el('options'), values=answers(q), free=q.kind==='text', multi=q.kind==='multi';
      root.querySelectorAll('.qe-types button').forEach(b=>b.setAttribute('aria-pressed',String(q.kind===b.dataset.kind)));
      list.parentElement.dataset.kind=q.kind;
      el('label').textContent=free?'Допустимые ответы':multi?'Отметьте все верные варианты':'Отметьте один верный ответ';
      el('hint').textContent=free?'Достаточно одного из 1–8 написаний. Регистр, лишние пробелы и разница между «е» и «ё» не учитываются.':
        multi?'Выберите не менее двух. Студенту нужно отметить все верные варианты и только их.':'Добавьте от 2 до 6 вариантов.';
      el('add-option').querySelector('span').textContent=free?'Ещё одно написание':'Вариант ответа';
      list.replaceChildren(...values.map((text,i)=>{
        const row=document.createElement('div');
        row.className='qe-option';
        const label=(free?'Написание ':'Вариант ')+(i+1);
        row.innerHTML=(free?'':`<label for="qe-correct-${i}" title="Отметить верным">
            <input id="qe-correct-${i}" type="${multi?'checkbox':'radio'}" name="qe-correct" aria-label="Верный вариант ${i+1}">
          </label>`)+`
          <textarea id="qe-option-${i}" rows="1" maxlength="${free?300:400}" aria-label="${label}" placeholder="${label}" required></textarea>
          ${tool('del-'+i,'Удалить вариант '+(i+1),'cross')}`;
        const check=row.querySelector('input'), field=row.querySelector('textarea'), remove=row.querySelector('button');
        if(check){
          check.checked=multi?q.multi.includes(i):i===q.single;
          check.onchange=()=>{
            mark();
            if(multi)q.multi=values.flatMap((_,j)=>el('correct-'+j).checked?[j]:[]);
            else q.single=i;
          };
        }
        field.value=free?text:text.replaceAll('↵','\n');
        field.oninput=()=>{mark();values[i]=free?field.value:field.value.replaceAll('\n','↵');fit(field)};
        remove.disabled=values.length<=(free?1:2);
        remove.onclick=()=>{
          if(remove.disabled)return;
          mark();
          values.splice(i,1);
          if(!free){
            if(q.single===i)q.single=-1;
            if(q.single>i)q.single--;
            if(q.multi)q.multi=q.multi.filter(n=>n!==i).map(n=>n>i?n-1:n);
          }
          showOptions(q);
          el('option-'+Math.min(i,values.length-1)).focus();
        };
        return row;
      }));
      list.querySelectorAll('textarea').forEach(fit);
      el('add-option').disabled=values.length>=limit(q);
    }
    function scenarioSize(edited,image){
      const lines=['Название: '+el('title').value.trim(),'Время: '+el('minutes').value];
      let images=0;
      for(const q of items){
        lines.push('', '? '+q.text.trim());
        const photo=q===edited?image:q.image;
        if(photo)images+=photo.length+3;
        for(const v of answers(q))lines.push('- '+v.trim());
        if(q.why.trim())lines.push('! '+q.why.trim());
      }
      const text=bytes(lines.join('\n')+'\n');
      return {text,total:text+images};
    }
    function validate() {
      const title=el('title').value.trim(), minutes=el('minutes').valueAsNumber;
      if(!title || title.length>160)return fail('Укажите название длиной до 160 символов.',el('title'));
      if(!Number.isInteger(minutes)||minutes<1||minutes>180)return fail('Укажите от 1 до 180 целых минут.',el('minutes'));
      const seen=new Map();
      for(const [i,q] of items.entries()){
        const reject=(message,id)=>{
          if(i!==index)showQuestion(i);
          return fail('Вопрос №'+(i+1)+'. '+message,el(id));
        };
        const key=normalized(q.text);
        if(!key || q.text.trim().length>900)return reject('Введите текст длиной до 900 символов.','text');
        if(seen.has(key))return reject('Этот текст уже есть в вопросе №'+seen.get(key)+'.','text');
        seen.set(key,i+1);
        const variants=new Map();
        const max=q.kind==='text'?300:400;
        for(const [j,option] of answers(q).entries()){
          const code=option.trim().includes('_') && /^[A-Za-z_][A-Za-z0-9_]*$/.test(option.trim());
          const value=q.kind==='text'?normalized(option).replace(/ё/g,'е'):code?option.trim():normalized(option);
          if(!value || option.trim().length>max)return reject('Заполните вариант '+(j+1)+' длиной до '+max+' символов.','option-'+j);
          if(variants.has(value))return reject('Этот ответ совпадает с вариантом '+variants.get(value)+'.','option-'+j);
          variants.set(value,j+1);
        }
        if(q.kind==='single' && (q.single<0 || q.single>=q.options.length))return reject('Отметьте верный вариант.','correct-0');
        if(q.kind==='multi' && q.multi.length<2)return reject('Отметьте не менее двух верных вариантов.','correct-0');
        if(q.why.trim().length>900)return reject('Сократите пояснение до 900 символов.','why');
      }
      const size=scenarioSize();
      if(size.text>TXT_LIMIT)return fail('Сократите текст квиза до 512 КиБ.',el('save'));
      if(size.total>TOTAL_LIMIT)return fail('Квиз вместе с изображениями должен помещаться в 3 МиБ. Уменьшите или удалите часть изображений.',el('save'));
      const result={
        title,minutes,
        questions:items.map(q=>({
          kind:q.kind, text:q.text.trim(), why:q.why.trim(),
          options:q.kind==='text'?[]:q.options.map(s=>s.trim()),
          correct:q.kind==='text'?q.accepted.map(s=>s.trim()):q.kind==='multi'?[...q.multi]:q.single,
          ...(q.image?{image:q.image}:{})
        }))
      };
      if(mode==='edit'){
        result.id=quiz.id;
        result.revision=quiz.revision;
      }
      return result;
    }
    async function save(launch) {
      if(busy)return;
      clearError();
      const result=validate();
      if(!result)return;
      lock(true);
      const button=el(launch?'launch':'save'),label=button.textContent;
      button.textContent='Сохраняем…';
      try {
        await onSave(result,launch);
        changed=false;
        observer.abort();
      } catch(e) {
        lock(false);
        button.textContent=label;
        fail(e.message,button);
      }
    }

    if(mode==='import')showImport();
    else showEditor(quiz);
  }
  window.QuizEditor={open};
})();
