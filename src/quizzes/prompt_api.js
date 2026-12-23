window.PQ = {
  escape: s => String(s).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch])),
  formatted(value,option=false) {
    const lines=String(value).split('↵').map(this.escape);
    if(lines.length===1)return lines[0];
    if(option)return '<code class="pq-snippet">'+lines.join('\n')+'</code>';
    const first=lines.shift();
    return first+'\n<code class="pq-snippet">'+lines.join('\n')+'</code>';
  },
  clock: v => [Math.floor(v/60), v%60].map(n=>String(n).padStart(2,'0')).join(':'),
  async request(action=null,fields={}) {
    if(window.PQ.ended)throw Object.assign(new Error('Кабинет изменился.'),{status:403});
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),['parse','getQuiz','getRun','saveQuiz'].includes(action)?45000:20000);
    try {
      const opts={cache:'no-store',signal:controller.signal,headers:{Accept:'application/json','X-Quiz-Actor':window.PQ.actor}};
      if(!action && fields.known)opts.headers['X-Quiz-Room']=String(fields.known);
      if(action){
        opts.method='POST';
        opts.headers['Content-Type']='application/json';
        opts.body=JSON.stringify({action,...fields});
      }
      const r=await fetch(location.pathname+'/state',opts);
      if(r.redirected||[401,403,412].includes(r.status)){
        const changed=r.status===412;
        const message=changed?'В этом браузере сменился пользователь. Откройте квиз заново.':'Сеанс завершён. Войдите в кабинет заново.';
        if(!window.PQ.ended){
          window.PQ.ended=true;
          dispatchEvent(new Event('pq-ended'));
          document.getElementById('pq-notice').textContent=message;
          const view=document.getElementById('pq-view');
          const link=document.createElement('a');
          link.href=changed?location.pathname:'/login';
          link.className='button';link.textContent=changed?'Открыть квиз':'Войти в кабинет';
          view.inert=false;view.replaceChildren(link);
        }
        throw Object.assign(new Error(message),{status:403});
      }
      const value=await r.json().catch(()=>null);
      if(!r.ok || !value)throw Object.assign(new Error(value?.error || 'Не удалось получить данные. Повторите попытку.'),{status:r.status});
      return value;
    }catch(e){
      if(e.status)throw e;
      throw new Error('Связь с порталом прервалась.');
    }finally{clearTimeout(timeout)}
  }
};
