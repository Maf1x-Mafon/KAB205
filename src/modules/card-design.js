(()=>{
const seedNode=document.getElementById('card-design-seed'),form=document.getElementById('card-design-form');if(!seedNode||!form)return;
const seed=JSON.parse(seedNode.textContent),editor=document.getElementById('card-design'),preview=editor.querySelector('.card-design-preview'),cover=preview.querySelector('.custom-module-cover'),title=cover.querySelector('.cover-title'),number=cover.querySelector('.cover-number'),status=document.getElementById('card-design-status'),save=form.querySelector('button[type=submit]');
const imageLayer=cover.querySelector('.card-cover-image'),shade=cover.querySelector('.card-cover-shade');
let image=null,removeImage=false,processing=false;
const mobileView=matchMedia('(max-width:767px)');
function lockMobile(){for(const input of form.elements)input.disabled=mobileView.matches;save.disabled=mobileView.matches||processing;}
mobileView.addEventListener('change',lockMobile);lockMobile();

const numeric=['height','overlay','scale','focusX','focusY','titleX','titleY','titleWidth','titleSize','numberX','numberY','numberSize'];
const props={background:'--cover-bg',titleColor:'--cover-title',accent:'--cover-accent',height:'--cover-height',overlay:'--cover-overlay',focusX:'--cover-focus-x',focusY:'--cover-focus-y',titleX:'--cover-title-x',titleY:'--cover-title-y',titleWidth:'--cover-title-width',titleSize:'--cover-title-size',numberX:'--cover-number-x',numberY:'--cover-number-y',numberSize:'--cover-number-size',titleAlign:'--cover-align'};
function values(){const v={...seed.config};for(const input of form.elements){if(!input.name)continue;v[input.name]=input.type==='checkbox'?input.checked:numeric.includes(input.name)?Number(input.value):input.value;}return v;}
function update(){
 const v=values();
 for(const [key,prop] of Object.entries(props)){let value=v[key];if(['height','titleSize','numberSize'].includes(key))value+='px';else if(['focusX','focusY','titleX','titleY','titleWidth','numberX','numberY'].includes(key))value+='%';else if(key==='overlay')value/=100;cover.style.setProperty(prop,value);}
 cover.dataset.pattern=v.pattern;title.textContent=v.heading.trim()||seed.title;number.hidden=!v.showNumber;
 const url=v.source==='generated'?seed.generated.image:(image||(!removeImage&&seed.config.image?'/card-covers/'+seed.config.image:''));
 cover.style.setProperty('--cover-fit',v.fit==='stretch'?'100% 100%':v.fit);cover.style.setProperty('--cover-scale',v.scale/100);
 imageLayer.hidden=shade.hidden=!url;
 imageLayer.style.backgroundImage=url?'url("'+url+'")':'';
 if(url)cover.style.backgroundImage='none';else cover.style.removeProperty('background-image');
 for(const output of editor.querySelectorAll('output[data-value]'))output.value=v[output.dataset.value];
}
function populate(v){seed.config={...v};for(const input of form.elements){if(!input.name||!(input.name in v))continue;if(input.type==='checkbox')input.checked=v[input.name];else{input.value=v[input.name];if(input.tagName==='SELECT')input.dispatchEvent(new Event('change',{bubbles:true}));}}update();}
form.addEventListener('input',update);form.addEventListener('change',update);
document.getElementById('generate-card-design').onclick=()=>{
 if(mobileView.matches||processing)return;
 form.elements.namedItem('source').value='generated';
 for(const key of ['background','titleColor','accent'])form.elements.namedItem(key).value=seed.generated[key];
 update();status.textContent='Обложка создана по названию модуля. Нажмите «Сохранить оформление».';
};
function move(inputName,value){const input=form.elements.namedItem(inputName);input.value=Math.max(Number(input.min),Math.min(Number(input.max),value)).toFixed(2);update();}
function draggable(el,xName,yName,label){
 el.tabIndex=0;el.setAttribute('role','button');el.setAttribute('aria-label',label+'. Перемещайте стрелками или перетаскивайте');el.classList.add('card-draggable');
 let drag=null;
 el.addEventListener('pointerdown',event=>{if(mobileView.matches||event.button!==0)return;event.preventDefault();const bounds=cover.getBoundingClientRect(),r=el.getBoundingClientRect();drag={pointer:event.pointerId,x:event.clientX,y:event.clientY,startX:(r.left+r.width/2-bounds.left)/bounds.width*100,startY:(r.top+r.height/2-bounds.top)/bounds.height*100,w:bounds.width,h:bounds.height};el.setPointerCapture(event.pointerId);el.classList.add('dragging');});
 el.addEventListener('pointermove',event=>{if(!drag||event.pointerId!==drag.pointer)return;move(xName,drag.startX+(event.clientX-drag.x)/drag.w*100);move(yName,drag.startY+(event.clientY-drag.y)/drag.h*100);});
 function end(){drag=null;el.classList.remove('dragging');}
 el.addEventListener('pointerup',end);el.addEventListener('pointercancel',end);
 el.addEventListener('keydown',event=>{if(mobileView.matches)return;if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();const step=event.shiftKey?5:1;const key=event.key.includes('Left')||event.key.includes('Right')?xName:yName;move(key,Number(form.elements.namedItem(key).value)+(event.key==='ArrowLeft'||event.key==='ArrowUp'?-step:step));});
}
draggable(title,'titleX','titleY','Заголовок');draggable(number,'numberX','numberY','Номер модуля');
editor.querySelectorAll('[data-preview-width]').forEach(button=>button.onclick=()=>{preview.style.width=button.dataset.previewWidth==='fluid'?'100%':'320px';editor.querySelectorAll('[data-preview-width]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));});
const fileInput=document.getElementById('card-cover-file');
fileInput.onchange=async()=>{
 if(mobileView.matches)return;const file=fileInput.files[0];if(!file)return;
 if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>10*1024*1024){status.textContent='Выберите JPG, PNG или WebP размером до 10 МБ.';fileInput.value='';return;}
 processing=true;save.disabled=true;status.textContent='Подготавливаем и сжимаем изображение…';
 let bitmap;
 try{
  bitmap=await createImageBitmap(file);
  const scale=Math.min(1,1600/bitmap.width,1000/bitmap.height),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height);
  let quality=.84,blob;
  do{blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',quality));quality-=.1;}while(blob&&blob.size>650000&&quality>=.44);
  if(!blob||blob.type!=='image/webp'||blob.size>1500000)throw Error('Не удалось сжать фон. Выберите изображение меньшего размера.');
  image=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob);});
  removeImage=false;form.elements.namedItem('source').value='custom';update();
  status.textContent='Подготовлено: '+canvas.width+' × '+canvas.height+' px, '+Math.round(blob.size/1024)+' КБ. Нажмите «Сохранить оформление».';
 }catch(error){status.textContent=error.message||'Не удалось обработать изображение.';}
 finally{bitmap?.close();processing=false;save.disabled=false;}
};
document.getElementById('remove-card-image').onclick=()=>{if(mobileView.matches||processing)return;image=null;removeImage=true;fileInput.value='';form.elements.namedItem('source').value='custom';update();status.textContent='Изображение будет убрано после сохранения.';};
async function send(payload){
 const r=await fetch('/admin/module-card/'+seed.course,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 const data=await r.json();if(!r.ok||!data.ok)throw Error(data.error||'Не удалось сохранить оформление');return data;
}
form.onsubmit=async event=>{
 event.preventDefault();if(mobileView.matches||processing)return;save.disabled=true;status.textContent='Сохраняем оформление…';
 try{const config=values();const data=await send({config,image:config.source==='custom'?image:null,removeImage});image=null;removeImage=false;populate(data.config);status.textContent='Оформление сохранено. Оно применяется к этому модулю у всех пользователей.';}
 catch(error){status.textContent=error.message;}finally{save.disabled=false;}
};
document.getElementById('reset-card-design').onclick=async()=>{
 if(mobileView.matches||processing)return;
 if(!confirm('Вернуть обложку по названию модуля для всех пользователей?'))return;
 save.disabled=true;
 try{const data=await send({reset:true});image=null;removeImage=false;fileInput.value='';populate(data.config);status.textContent='Обложка по названию восстановлена.';}
 catch(error){status.textContent=error.message;}finally{save.disabled=false;}
};
populate(seed.config);
})();
