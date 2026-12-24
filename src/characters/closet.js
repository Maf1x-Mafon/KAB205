(() => {
  'use strict';
  const sections = {
    clothes: ['Одежда', 'top', 'pants', 'shoes', 'hat'],
    appearance: ['Внешность', 'skin', 'hair', 'color', 'glasses'],
    podium: ['Подиум', 'motion']
  };
  const moves = {dance: 'Танец', wave: 'Приветствие', jump: 'Прыжок', cheer: 'Победа',sway:'Качание',float:'Полёт',flip:'Сальто',spin:'Пируэт',star:'Звезда'};
  // Thumbnails use the same illustrated layers and palette as the large preview.
  const parts = {
    top: ['Верх', '18 74 92 54', 'M8 4l-6 4 3 5 3-2v10h8V11l3 2 3-5-6-4a4 4 0 0 1-8 0Z'],
    pants: ['Низ', '25 102 78 52', 'M6 3h12l2 18h-6l-2-11-2 11H4L6 3Zm0 4h12'],
    shoes: ['Обувь', '25 102 78 52', 'M3 8c3 2 6 1 8-3l4 6 5 2q2 1 2 4v2H2v-8l1-3Zm-1 8h20m-9-8-3 2m5 1-3 2'],
    hat: ['Шапки', '6 0 116 102', 'M4 15v-3a8 8 0 0 1 16 0v3M3 15h18v5H3zM12 4v-2m-2 0h4'],
    skin: ['Тон кожи', '6 0 116 102', 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9 10v1m6-1v1m-6 4q3 3 6 0'],
    hair: ['Волосы', '6 0 116 102', 'M4 15C1 4 9 1 15 4c5 1 7 6 5 11l-4-6q-7 5-12 6Zm1 0a7 7 0 0 0 14 0'],
    color: ['Цвет', '6 0 116 102', 'M12 2C9 7 5 10 5 14a7 7 0 0 0 14 0c0-4-4-7-7-12Zm-3 12q0 3 3 3'],
    glasses: ['Очки', '6 0 116 102', 'M10 14a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm12 0a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm-12-1q2-2 4 0M2 14l2-8m18 8-2-8']
  };
  if(window.staffKit){
    sections.podium[0]='Анимации';parts.top[0]='Костюм';
    Object.assign(moves,{excellent:'Отлично',dismiss:'Отчислен'});
  }
  function rewardFor(part,value) {
    const basic=part==='top'&&+value>=1&&+value<=7?110+(+value):part==='pants'&&+value>=1&&+value<=4?130+(+value):part==='shoes'&&+value>=1&&+value<=4?140+(+value):part==='hat'&&+value>0?150+(+value):part==='glasses'&&+value>0?160+(+value):0;
    const gameItem=window.QuizWardrobeRewards?.[part]?.find(x=>x.index===+value);
    const id=window.staffKit?0:gameItem?gameItem.reward:basic?basic:part==='top'&&+value>=32?400+(+value)-32:part==='top'&&+value>=12?100+(+value)-12:part==='top'&&+value<10?+value:part==='pants'&&+value>=5&&+value<8?5+(+value):part==='shoes'&&+value>=5&&+value<9?10+(+value):0;
    return {basic,gameItem,id};
  }
  function available(id) {
    return !id || window.unlocks?.includes(id);
  }
  const icon = path => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
  const check = icon('M5 12l4 4 10-10');
  let current;

  function close() {
    const dialog = current;
    current = null;
    if (dialog?.open) dialog.close();
    dialog?.remove();
  }

  // Keep the angle on the persistent frame. The model itself is replaced
  // whenever a garment or celebration changes.
  function setupTurn(frame, dialog) {
    const ready = () => frame.classList.contains('qc-model-ready');
    const degrees = () => ((Math.round(Number(frame.dataset.yaw) * 180 / Math.PI) % 360) + 360) % 360;
    const updateValue = () => {
      const deg = degrees();
      frame.setAttribute('aria-valuenow', String(deg));
      frame.setAttribute('aria-valuetext', deg + '°');
    };
    let drag;
    function sync() {
      if (!ready()) {
        drag = null;
        for (const name of ['tabindex','role','title','aria-label','aria-valuemin','aria-valuemax','aria-valuenow','aria-valuetext']) {
          frame.removeAttribute(name);
        }
        frame.setAttribute('aria-hidden', 'true');
        return;
      }
      frame.removeAttribute('aria-hidden');
      frame.tabIndex = 0;
      frame.setAttribute('role', 'slider');
      frame.title = 'Поверните персонажа перетаскиванием или стрелками влево и вправо';
      frame.setAttribute('aria-label', frame.title);
      frame.setAttribute('aria-valuemin', '0');
      frame.setAttribute('aria-valuemax', '359');
      updateValue();
    }
    function turn(angle) {
      if (!ready()) return;
      frame.dataset.yaw = String(angle);
      updateValue();
      window.Quiz3D?.turn?.(frame, angle);
    }
    const observer = new MutationObserver(sync);
    observer.observe(frame, {attributes:true, attributeFilter:['class']});
    dialog.addEventListener('close', () => observer.disconnect(), {once:true});
    sync();
    frame.onpointerdown = e => {
      if (!ready() || !e.isPrimary || e.button !== 0) return;
      drag = {id:e.pointerId, x:e.clientX, start:Number(frame.dataset.yaw), width:Math.max(1, frame.clientWidth)};
      frame.setPointerCapture(e.pointerId);
    };
    frame.onpointermove = e => {
      if (drag?.id === e.pointerId) turn(drag.start + (e.clientX - drag.x) * Math.PI / drag.width);
    };
    frame.onpointerup = frame.onpointercancel = frame.onlostpointercapture = e => {
      if (drag?.id === e.pointerId) drag = null;
    };
    frame.onkeydown = e => {
      if (!ready() || e.altKey || e.metaKey || e.ctrlKey) return;
      const step = {ArrowLeft:-1, ArrowRight:1, ArrowUp:1, ArrowDown:-1}[e.key];
      if (!step && e.key !== 'Home' && e.key !== 'End') return;
      e.preventDefault();
      turn(step ? Number(frame.dataset.yaw) + step * Math.PI / 12 : (e.key === 'Home' ? 0 : 359 * Math.PI / 180));
    };
  }

  function open(look, onSave) {
    const parent = document.getElementById('pq');
    const art = window.QuizArt;
    if (!parent || !art || typeof onSave !== 'function') return;
    close();
    const draft = {gender:look?.gender===1?1:0};
    for (const key of Object.keys(parts)) {
      const index = look?.[key];
      draft[key] = Number.isInteger(index) && art.options[key][index] != null ? index : 0;
    }
    draft.motion = Object.keys(moves).includes(look?.motion) ? look.motion : 'dance';
    let segment = 'clothes', saving = false;
    const selected = {clothes: 'top', appearance: 'skin', podium: 'motion'};
    const inline=parent.hasAttribute('data-inline-closet'); const dialog=document.createElement(inline?'div':'dialog');
    current = dialog;
    dialog.id = 'qd-closet';
    dialog.setAttribute('aria-labelledby', 'qd-title');
    dialog.innerHTML = `
      <div class="qd-head">
        <h2 id="qd-title">Мой персонаж</h2>
        <button type="button" class="qd-x" aria-label="Закрыть без сохранения" >${icon('M6 6l12 12M6 18 18 6')}</button>
      </div>
      <div class="qd-body">
        <div class="qd-stage">
          <div class="qd-display" data-yaw="0" aria-hidden="true"></div>
          <div class="qd-tools">
            <span class="qd-turn-hint" aria-hidden="true">↔ Повернуть</span>
            <button type="button" class="qd-roll">${icon('M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Zm1.5 4.5h.25m8.75 0h.25M12 12h.25M7.5 16.5h.25m8.75 0h.25')}Случайный образ</button>
          </div>
        </div>
        <div class="qd-catalog">
          <div class="qd-segments" role="group" aria-label="Разделы гардероба">
            ${Object.entries(sections).map(([key, [name]]) =>
              `<button type="button" data-section="${key}">${name}</button>`).join('')}
          </div>
          <div class="qd-gender" role="group" aria-label="Пол персонажа"><button type="button" data-gender="0">Мужской</button><button type="button" data-gender="1">Женский</button></div>
          <div class="qd-parts" role="group" aria-label="Что изменить"></div>
          <div class="qd-description" role="status"></div>
          <div class="qd-options" role="group" tabindex="0" aria-label="Каталог вещей. Прокрутите, чтобы увидеть больше"></div><p class="qd-item-hint" role="status" hidden></p>
        </div>
      </div>
      <div class="qd-footer">
        <div role="alert" class="qd-error" hidden></div>
        <button type="button" class="qd-cancel">Отмена</button>
        <button type="button" class="qd-save">${check}Сохранить</button>
      </div>`;
    parent.appendChild(dialog);
    const find = sel => dialog.querySelector(sel);
    const choices = find('.qd-options'), categories = find('.qd-parts');
    const error = find('.qd-error'), save = find('.qd-save');
    const pressed = (el, yes) => el.setAttribute('aria-pressed', String(yes));
    const frame = find('.qd-display');
    setupTurn(frame, dialog);

    function preview() {
      const part = selected[segment];
      const podium = part === 'motion';
      frame.innerHTML = art.draw(draft, podium || window.staffKit ? draft.motion : 'idle');
      const description = find('.qd-description');
      if (podium) {
        description.textContent = window.staffKit?'Выберите движение. Штампы видны только в анимации.':'Выберите, как персонаж отпразднует призовое место.';
      } else {
        const list = art.options[part];
        const count = document.createElement('span');
        count.textContent = (draft[part] + 1) + ' / ' + list.length;
        description.textContent = parts[part][0];
        if (part === 'color' && draft.hair === 7) description.textContent += ' (без волос цвет не виден)';
        description.append(count);
      }
      for (const btn of choices.children) pressed(btn, btn.dataset.value === String(draft[part]));
    }

    function displayChoices() {
      const part = selected[segment];
      const podium = part === 'motion';
      for (const btn of categories.children) pressed(btn, btn.dataset.part === part);
      choices.setAttribute('aria-label', podium ? 'Анимация на подиуме' : part === 'color' ? 'Цвет волос' : parts[part][0]);
      choices.classList.toggle('qd-moves', podium);
      choices.classList.toggle('qd-four', podium || part === 'glasses');
      choices.replaceChildren();choices.scrollTop=0;
      const hint=find('.qd-item-hint');hint.hidden=true;
      const items = podium ? (window.staffKit?staffKit.moves.map(k=>[k,moves[k]]):Object.entries(moves)) : Object.entries(art.options[part]);
      for (const [value, label] of items) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.dataset.value = value;
        btn.title = label;
        btn.setAttribute('aria-label', label);
        const outfit = {...draft};
        if (!podium) outfit[part] = Number(value);
        if (['skin', 'hair', 'color'].includes(part)) outfit.hat = 0;
        if (part === 'skin') outfit.glasses = 0;
        if (part === 'color' && outfit.hair === 7) outfit.hair = 0;
        const artBox = document.createElement('span');
        artBox.className = 'qd-sample';
        artBox.setAttribute('aria-hidden', 'true');
        artBox.innerHTML = podium || !art.sample ? art.draw(outfit, podium ? value : 'idle') :
          `<svg viewBox="${parts[part][1]}" width="100%" height="100%" stroke-linecap="round" stroke-linejoin="round">${art.sample(outfit, part)}</svg>`;
        btn.append(artBox);
        if (podium) btn.append(label);
        btn.insertAdjacentHTML('beforeend', '<span class="qd-check">' + check + '</span>');
        const {basic,gameItem,id}=rewardFor(part,value);
        const level={"8": 5, "15": 8, "10": 10, "9": 15, "16": 18, "11": 20, "17": 25, "12": 30}[id];
        const goals={100:'Повесьте игрушку на ёлку',101:'Смените тон кожи и сохраните',102:'Сохраните своего персонажа',103:'Пройдите 1 урок',104:'Пройдите 2 урока',105:'Пройдите 3 урока',106:'Пройдите 5 уроков',107:'Пройдите 10 уроков'};for(let j=0;j<12;j++)goals[108+j]=[0,1,2,3,5,8,10,12,15,20,25,30][j]===0?"Сохраните своего персонажа":"Пройдите "+[0,1,2,3,5,8,10,12,15,20,25,30][j]+" уроков";if(basic){const step=(+value);goals[basic]=step===1?'Сохраните своего персонажа':step===2?'Смените тон кожи и сохраните':step===3?'Повесьте игрушку на ёлку':step===4?'Пройдите 1 урок':step===5?'Пройдите 2 урока':step===6?'Пройдите 3 урока':'Пройдите 5 уроков'}["Добавьте друга", "Присоединитесь к квизу", "Пройдите 7 уроков", "Пройдите 16 уроков", "Откройте гардероб в праздник «Новый год»", "Откройте гардероб в праздник «Рождество»", "Откройте гардероб в праздник «Старый Новый год»", "Откройте гардероб в праздник «Крещение»", "Откройте гардероб в праздник «День студента»", "Откройте гардероб в праздник «День святого Валентина»", "Откройте гардероб в праздник «День защитника Отечества»", "Откройте гардероб в праздник «8 Марта»", "Откройте гардероб в праздник «Масленица»", "Откройте гардероб в праздник «Весеннее равноденствие»", "Откройте гардероб в праздник «День смеха»", "Откройте гардероб в праздник «День космонавтики»", "Откройте гардероб в праздник «Вербное воскресенье»", "Откройте гардероб в праздник «Пасха»", "Откройте гардероб в праздник «Праздник Весны и Труда»", "Откройте гардероб в праздник «День Победы»", "Откройте гардероб в праздник «День славянской письменности и культуры»", "Откройте гардероб в праздник «Последний звонок»", "Откройте гардероб в праздник «День защиты детей»", "Откройте гардероб в праздник «День России»", "Откройте гардероб в праздник «Троица»", "Откройте гардероб в праздник «Иван Купала»", "Откройте гардероб в праздник «День семьи, любви и верности»", "Откройте гардероб в праздник «День знаний»", "Откройте гардероб в праздник «День учителя»", "Откройте гардероб в праздник «Хеллоуин»", "Откройте гардероб в праздник «День народного единства»"].forEach((g,i)=>goals[400+i]=g);if(gameItem)goals[id]=gameItem.goal;const goal=goals[id]||(id===18?'От преподавателя':level+' уроков');if(!available(id)){
          btn.title=label+' · '+goal;
          btn.setAttribute('aria-label',btn.title);
          btn.dataset.locked='1';btn.setAttribute('aria-disabled','true');const lock=document.createElement('span');lock.className='qd-lock';lock.textContent='🔒';lock.ariaHidden='true';btn.append(lock)
        }
        choices.append(btn);
      }
      preview();
    }

    const gender=find('.qd-gender');
    gender.onclick=e=>{
      const button=e.target.closest('[data-gender]');
      if(!button||saving)return;
      draft.gender=Number(button.dataset.gender);
      displaySection();
    };
    function displaySection() {
      gender.hidden=segment!=='appearance';
      for(const btn of gender.children)pressed(btn,Number(btn.dataset.gender)===draft.gender);
      for (const btn of find('.qd-segments').children) pressed(btn, btn.dataset.section === segment);
      categories.hidden = segment === 'podium';
      categories.innerHTML = segment === 'podium' ? '' : sections[segment].slice(1).map(key =>
        `<button type="button" data-part="${key}">${icon(parts[key][2])}${parts[key][0]}</button>`).join('');
      displayChoices();
    }

    find('.qd-segments').onclick = e => {
      const btn = e.target.closest('[data-section]');
      if (!btn || saving || segment === btn.dataset.section) return;
      segment = btn.dataset.section;
      displaySection();
    };
    categories.onclick = e => {
      const btn = e.target.closest('[data-part]');
      if (!btn || saving || selected[segment] === btn.dataset.part) return;
      selected[segment] = btn.dataset.part;
      displayChoices();
    };
    const hint=find('.qd-item-hint');
    const describe=btn=>{if(!btn)return;hint.textContent=btn.title;hint.hidden=false};
    choices.onpointerover=e=>{if(e.pointerType==='mouse')describe(e.target.closest('button'))};
    choices.onfocusin=e=>describe(e.target.closest('button'));
    choices.onclick = e => {
      const btn = e.target.closest('[data-value]');
      if (!btn || saving) return;
      describe(btn);if(btn.dataset.locked)return;
      const part = selected[segment];
      draft[part] = part === 'motion' ? btn.dataset.value : Number(btn.dataset.value);
      error.hidden = true;
      preview();
    };
    find('.qd-roll').onclick = () => {
      if (saving) return;
      for (const key of Object.keys(parts)) {
        const choices = Object.keys(art.options[key]).map(Number).filter(value =>
          value !== draft[key] && available(rewardFor(key,value).id));
        if (choices.length) draft[key] = choices[Math.floor(Math.random()*choices.length)];
      }
      error.hidden = true;
      displayChoices();
    };
    find('.qd-x').onclick = find('.qd-cancel').onclick = () => { if (!saving) close(); };
    dialog.oncancel = e => {
      e.preventDefault();
      if (!saving) close();
    };
    dialog.onclose = () => {
      if (current === dialog) current = null;
      dialog.remove();
    };
    save.onclick = async () => {
      if (saving) return;
      saving = true;
      error.hidden = true;
      dialog.setAttribute('aria-busy', 'true');
      for (const btn of dialog.querySelectorAll('button')) btn.disabled = true;
      save.textContent = 'Сохраняем…';
      try {
        await onSave({...draft});
        if (current === dialog) close();
      } catch (err) {
        if (current !== dialog) return;
        saving = false;
        dialog.removeAttribute('aria-busy');
        for (const btn of dialog.querySelectorAll('button')) btn.disabled = false;
        save.innerHTML = check + 'Сохранить';
        error.textContent = err?.message || 'Не удалось сохранить образ. Попробуйте ещё раз.';
        error.hidden = false;
        save.focus();
      }
    };
    displaySection();
    if(inline){
      find('.qd-cancel').textContent='Сбросить изменения';
      find('.qd-cancel').onclick=()=>{if(!saving){dialog.dispatchEvent(new Event('close'));open(look,onSave)}};
      find('.qd-turn-hint').textContent='↔ Тяните влево или вправо';
    }else dialog.showModal();
  }
  window.QuizCloset = {open, close};
})();
