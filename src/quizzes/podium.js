(() => {
  'use strict';
  const esc = window.PQ.escape;
  const moves = [
    ['dance', 'Танец'], ['wave', 'Привет'], ['jump', 'Прыжок'], ['cheer', 'Победа'],['sway','Качание'],['float','Полёт'],['flip','Сальто'],['spin','Пируэт'],['star','Звезда']
  ];
  const icon = path => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
    stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
  const cup = icon('<path d="M6 4h12v4c0 5-2.8 8-6 8s-6-3-6-8Zm0 2H2c0 4 2 6 5 6m11-6h4c0 4-2 6-5 6m-5 4v4m-4 1h8"/>');
  const swap = icon('<path d="M4 9a8.5 8.5 0 0 1 15-2l2 3M15 10h6V4M20 15a8.5 8.5 0 0 1-15 2l-2-3m6 0H3v6"/>');
  const group = s => s.group ? `<span class="qs-group">${esc(s.group)}</span>` : '';

  function lobby(students) {
    if (!students.length) return '';
    return `<div class="qs-lobby" role="list" aria-label="Участники лобби">${students.map(s => `
      <div class="qs-guest${s.self ? ' qs-self' : ''}" role="listitem">
        ${s.self ? '<span class="qs-you">Вы</span>' : ''}
        <div class="qs-avatar" aria-hidden="true">${window.QuizArt.draw(s.look || {}, 'idle')}</div>
        <strong class="qs-name">${esc(s.name)}</strong>${group(s)}
      </div>`).join('')}</div>`;
  }

  function winner(student, total) {
    const rank = student.rank;
    const look = student.look || {};
    const [motion, label] = moves.find(([key]) => key === look.motion) || moves[0];
    const figure = `<div class="qs-figure" aria-hidden="true">${window.QuizArt.draw(look, motion)}</div>`;
    const medal = `<span class="qs-medal" aria-label="${rank} место">${rank}</span>`;
    return `<article class="qs-winner" data-rank="${rank}"
          data-qs-look="${esc(JSON.stringify(look))}" data-qs-motion="${motion}">
      <div class="qs-stand">${figure}<div class="qs-step">${medal}</div></div>
      <div class="qs-caption">
        <strong class="qs-name">${esc(student.name)}</strong>${group(student)}
        <span class="qs-time" aria-label="Время сдачи ${esc(student.timeLabel)}">${esc(student.timeLabel)}${student.auto ? '<small>Автосдача</small>' : ''}</span>
        <span class="qs-score">${student.score} <small>из ${esc(total)}</small></span>
      </div>
      <button type="button" class="qs-cycle" data-qs-action="cycle" title="Сменить анимацию"
              aria-label="Сменить анимацию для ${esc(student.name)}. Сейчас ${label}">
        ${swap}<span aria-live="polite" aria-atomic="true">${label}</span>
      </button>
    </article>`;
  }

  function podium(room) {
    const front = room.students.filter(s => s.rank >= 1 && s.rank <= 3).sort((a,b) => a.rank - b.rank);
    if (!front.length) return '<p class="pq-muted">Никто не ответил на вопросы. Призовых мест нет.</p>';
    // The central step belongs to first place. Keep the register in rank order.
    if (front.length > 1) [front[0], front[1]] = [front[1], front[0]];
    return `<section class="qs-podium" aria-label="Пьедестал">
      <div class="qs-head">
        <h3>${cup}Пьедестал</h3>
      </div>
      <p class="qs-rule">При равных баллах выше тот, кто быстрее сдал квиз.</p>
      <div class="qs-deck" data-size="${front.length}">
        <div class="qs-sparks" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>
        ${front.map(w => winner(w, room.total)).join('')}
      </div>
      <div class="qs-hint">Движения повторяются автоматически. Нажмите на название, чтобы сменить движение.</div>
    </section>`;
  }

  // Presentation-only overrides belong to the mounted stage. They never
  // edit a student's saved outfit or their preferred victory animation.
  function animate(person, change) {
    const data = person.dataset;
    if (change) {
      const next = (moves.findIndex(([key]) => key === data.qsMotion) + 1) % moves.length;
      const [motion, label] = moves[next];
      data.qsMotion = motion;
      const button = person.querySelector('.qs-cycle');
      button.querySelector('span').textContent = label;
      const name = person.querySelector('.qs-name').textContent;
      button.setAttribute('aria-label', `Сменить анимацию для ${name}. Сейчас ${label}`);
    }
    person.querySelector('.qs-figure').innerHTML = window.QuizArt.draw(JSON.parse(data.qsLook), data.qsMotion);
  }

  document.getElementById('pq').addEventListener('click', event => {
    const button = event.target.closest('.qs-podium button[data-qs-action]');
    if (!button) return;
    if (button.dataset.qsAction === 'cycle') {
      animate(button.closest('.qs-winner'), true);
    }
  });
  window.QuizStage = {lobby, podium};
})();
