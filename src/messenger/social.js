const mascots=Array.from('🐶🐱🐭🐹🐰🦊🐻🐼🐨🐯🦁🐮🐷🐸🐵🐔🐧🐦🐤🦆🦉🦇🐺🐴🦄🐝🐛🦋🐌🐞🐢🐍🦎🐙🦑🦐🦀🐡🐠🐟🐬🐳🦈🐊🐅🐆🦓🦍🐘🦏🐪🦒🐃🐂🐏🐑🐐🦌🐕🐩🐈🐓🦃🕊🐇🐿🦔🐾🌵🌲🌱🌴🌷🌹🌻🌼🌸🌈🌞🌛⭐🌎🪐🍏🍎🍐🍊🍋🍌🍉🍇🍓🫐🍒🥝🍍🥥🥑🥦🥕🍕').slice(0,100)
const captions=['Привет!','Спасибо!','Ура!','Согласен!','Всё получится','До встречи!','Отлично!','Уже в пути']
function renderMedia(body,parent){
 const s=/^\[sticker:(\d{1,2}):([0-7])\]$/.exec(body),g=/^\[gif:(\d{1,2})\]$/.exec(body)
 if(g&&+g[1]<__GIF_COUNT__){if(parent.classList.contains('messenger-bubble')){
   parent.style.width='fit-content';
   parent.style.maxWidth='min(88%,260px)';
   parent.style.textAlign='left';
  }
  const img=element('img',undefined,parent);img.width=126;img.height=126;img.src='/messenger/gif/'+Number(g[1]);img.alt='GIF';img.loading='lazy';img.style='display:block;margin:6px auto;width:min(126px,100%);height:auto;aspect-ratio:1';return}
 if(!s)return element('p',body,parent)
 const card=element('span',undefined,parent)
 card.style='display:grid;place-items:center;padding:8px;border-radius:20px;color:white;font-weight:700;background:hsl('+s[1]*137+' 45% 33%)'
 element('span',mascots[+s[1]],card).style='font-size:44px;line-height:1.4;transform:rotate('+(s[2]*4-14)+'deg)'
 element('span',captions[s[2]],card)
}
;(()=>{
 const dialog=element('dialog',undefined,document.body)
 dialog.style='width:min(460px,94vw);max-height:82dvh;box-sizing:border-box;border:1px solid #97866c;border-radius:20px;background:var(--surface,#262321);color:inherit;padding:16px;overflow:auto'
 const row=p=>{const r=element('div',undefined,p);r.style='display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:10px';return r}
 function btn(p,label,fn){
  const b=element('button',label,p);b.type='button';b.style='width:auto;min-height:38px;padding:7px 11px;border-radius:14px;background:#ffb331;color:#23180a;font-size:14px;line-height:1.25'
  b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){alert(e.message)}finally{b.disabled=false}};return b
 }
 function open(label){
  dialog.replaceChildren();const h=row(dialog);element('strong',label,h).style.flex='1';btn(h,'Закрыть',()=>dialog.close());dialog.showModal()
  return element('div',undefined,dialog)
 }
 const links=row(document.querySelector('.messenger-sidebar'))
 document.getElementById('chat-search').before(links)
 async function call(data){
  const r=await fetch('/messenger/social',data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'})
  const result=await r.json();if(!r.ok)throw Error(result.error||'Повторите позже')
  return result
 }
 function field(p,placeholder){
  const t=element('textarea',undefined,p);t.placeholder=placeholder;t.maxLength=4000;t.style='width:100%;box-sizing:border-box;margin:6px 0;padding:10px;border-radius:12px;font:inherit';return t
 }
 function enter(key){dialog.close();search.value='';switchRoom(key);load()}
 async function friends(){
  const data=await call(),p=open('Друзья'),q=field(p,'Имя или фамилия'),list=element('div',undefined,p)
  q.rows=1;const find=btn(p,'Найти',async()=>draw(await call({op:'search',q:q.value.trim()})));p.append(list)
  q.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();find.click()}}
  function draw(d){
   list.replaceChildren()
   if(!d.items.length)element('p','Укажите хотя бы две буквы имени или фамилии.',list)
   for(const {id,name,state,room:key} of d.items){
    element('p',name,list);const r=row(list)
    function action(label,op){btn(r,label,async()=>{
     if(state==='friend'&&!confirm('Удалить из друзей и удалить переписку у обоих?'))return
     draw(await call({op,id}));load()
    })}
    if(state==='new')action('Добавить','invite')
    if(state==='in')action('Принять','accept')
    if(state==='friend')btn(r,'Написать',async()=>{
     if(inbox?.rooms[key]?.hidden)await api({action:'reopen',room:key,viewer:inbox.login,through:0,confirm:true})
     enter(key)
    })
    if(state!=='new')action(({friend:'Удалить из друзей',out:'Отменить заявку',in:'Отклонить'})[state],'remove')
   }
  }
  draw(data)
 }
 const main=btn(links,student?'Друзья':'Вопросы',student?friends:questions)
 async function questions(){
  const d=await call(),p=open(student?'Задать вопрос':'Вопросы студентов')
  if(student&&d.pending){element('p','Ожидает ответа · '+d.pending,p);return}
  if(!student&&!d.questions.length)element('p','Новых вопросов нет',p)
  for(const item of student?[{}]:d.questions){
   element('p',student?'Вопрос увидят сотрудники. Первый ответ откроет личный чат.':item.name+' · '+item.group_code,p)
   if(!student)element('p',item.body,p).style.overflowWrap='anywhere'
   const t=field(p,student?'Ваш вопрос':'Ваш ответ')
   btn(p,student?'Отправить':'Ответить лично',async()=>{
    const result=await call({op:student?'ask':'answer',id:item.id,body:t.value.trim()})
    if(student)p.textContent='Вопрос отправлен. Ответ появится в личном чате.'
    else enter(result.room)
   })
  }
 }
 if(student)btn(links,'Задать вопрос',questions)
 async function count(){if(document.hidden)return;try{const d=await call(),n=student?d.items.filter(x=>x.state==='in').length:d.questions.length;main.textContent=(student?'Друзья':'Вопросы')+(n?' · '+n:'')}catch{}}
 count();setInterval(count,20000);dialog.onclose=count
 const picker=btn(form,'☺',()=>{if(reactions.matches(':popover-open'))reactions.hidePopover();else showReactions()})
 const reactions=element('section',undefined,document.body);reactions.id='chat-reactions';reactions.popover='auto';reactions.setAttribute('aria-label','Эмодзи и реакции');
 let closeTimer;
 function showReactions(){if(form.hidden)return;clearTimeout(closeTimer);reactions.showPopover();positionReactions()}
 function positionReactions(){if(!reactions.matches(':popover-open'))return;const r=picker.getBoundingClientRect(),h=reactions.getBoundingClientRect().height;reactions.style.left=Math.max(8,Math.min(innerWidth-reactions.offsetWidth-8,r.left))+'px';reactions.style.top=Math.max(8,r.top-h-8)+'px'}
 function later(){if(matchMedia('(hover:hover)').matches)closeTimer=setTimeout(()=>{if(!reactions.contains(document.activeElement))reactions.hidePopover()},280)}
 picker.onpointerenter=()=>{if(matchMedia('(hover:hover)').matches)showReactions()};picker.onpointerleave=later;reactions.onpointerenter=()=>clearTimeout(closeTimer);reactions.onpointerleave=later;
 picker.setAttribute('aria-controls',reactions.id);picker.setAttribute('aria-expanded','false');
 reactions.addEventListener('toggle',e=>{picker.setAttribute('aria-expanded',String(e.newState==='open'));if(e.newState==='open')positionReactions()});
 addEventListener('resize',positionReactions);addEventListener('scroll',positionReactions,{passive:true,capture:true});
 const watchForm=new MutationObserver(()=>{if(form.hidden)reactions.hidePopover()});watchForm.observe(form,{attributes:true,attributeFilter:['hidden']});
 function buildReactions(){
  const p=element('div',undefined,reactions),tabs=row(p),grid=element('div',undefined,p)
  grid.style='display:grid;grid-template-columns:repeat(auto-fit,minmax(min(120px,100%),1fr));gap:6px'
  function media(code){const b=btn(grid,'',()=>{reactions.hidePopover();send(code)});b.style='background:transparent;padding:2px;min-width:0';renderMedia(code,b);return b}
  const emoji=()=>{grid.replaceChildren();const r=row(grid);r.style.gridColumn='1/-1'
   for(const c of '😀😃😁😅😂🙂😊😇🙃😉😍🤩😎🤓🧐🥳😌😴😥😮🤔🤗🙌👏👍👌✌🙏🤝💪❤💛💚💙💜🌟🔥✨🎉🏆📚💡✅')btn(r,c,()=>{text.setRangeText(c,text.selectionStart,text.selectionEnd,'end');reactions.hidePopover();text.focus();fitSoon()}).style='font-size:24px;padding:6px;background:transparent'
  }
  btn(tabs,'Эмодзи',emoji)
  btn(tabs,'Стикеры',()=>{
   grid.replaceChildren();const select=element('select',undefined,grid);select.style='grid-column:1/-1;width:100%;font:inherit;padding:10px';select.ariaLabel='Набор стикеров'
   let hits={};try{hits=JSON.parse(localStorage.kabStickerHits||'{}')}catch{}
   for(const i of mascots.map((_,i)=>i).sort((a,b)=>(hits[b]||0)-(hits[a]||0)))element('option',mascots[i]+'  Набор '+(i+1),select).value=i
   select.onchange=()=>{grid.replaceChildren(select);const i=select.value;captions.forEach((_,j)=>media('[sticker:'+i+':'+j+']').addEventListener('click',()=>{hits[i]=(hits[i]||0)+1;try{localStorage.kabStickerHits=JSON.stringify(hits)}catch{}}))}
   select.onchange()
  })
  if(__GIF_COUNT__)btn(tabs,'GIF',()=>{grid.replaceChildren();for(let i=0;i<__GIF_COUNT__;i++)media('[gif:'+i+']');const credit=element('a','Google · Noto Emoji · CC BY 4.0',grid);credit.href='https://googlefonts.github.io/noto-emoji-files/?view=docs';credit.target='_blank';credit.rel='noopener noreferrer';credit.style.gridColumn='1/-1'})
  emoji()
 }
 buildReactions();
 picker.className='chat-emotions';picker.title='Эмодзи, стикеры и GIF';picker.ariaLabel=picker.title;
 text.after(picker);picker.removeAttribute('style');form.classList.add('with-emotions');
 const style=element('style',undefined,document.head);style.textContent=`
 #messenger-compose.with-emotions{display:flex!important;align-items:flex-end!important;gap:8px!important;flex-wrap:nowrap!important}
 #messenger-compose.with-emotions textarea{flex:1 1 0!important;min-width:0!important;padding:12px!important}
 #messenger-compose.with-emotions .chat-emotions{position:static!important;flex:0 0 42px!important;min-width:42px!important;width:42px!important;height:42px!important;min-height:42px!important;margin:0 0 4px!important;padding:0!important;border:0!important;box-shadow:none!important;border-radius:13px!important;font-size:25px!important;background:var(--chat-input,var(--surface,#262321))!important;color:var(--chat-accent,#ffb331)!important;outline-offset:2px!important;line-height:1!important}
 #messenger-compose.with-emotions .chat-emotions:is(:hover,[aria-expanded=true]){background:var(--chat-wash,#76552a)!important}
 #messenger-compose.with-emotions>button[type=submit]{flex:0 0 auto!important;width:auto!important}
 #chat-reactions{position:fixed;inset:auto;margin:0;box-sizing:border-box;width:min(350px,calc(100vw - 16px));max-height:min(350px,65dvh);overflow:auto;border:1px solid var(--chat-border,#8c7757);border-radius:18px;padding:12px;background:var(--surface,#262321);color:var(--ink,#fff4df);box-shadow:0 14px 45px #0005;font:inherit;overscroll-behavior:contain}
 #chat-reactions::backdrop{background:transparent;pointer-events:none}
 #chat-reactions select{border-radius:12px;color:inherit;background:var(--surface,#262321);border:1px solid var(--chat-border,#8c7757)}
 @media(max-width:480px){#messenger-compose.with-emotions{gap:4px!important}#messenger-compose.with-emotions>button[type=submit]{padding-inline:10px!important}}
 `;
})()
