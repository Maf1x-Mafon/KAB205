// A single WebGL renderer per quiz. All views share the meshes, lighting and
// drawing buffer. Still figures use a single frame, including crowded lobbies.
(() => {
 'use strict';
 const root=document.querySelector('#pq');
 if(!root || !window.THREE)return;
 const source=document.createElement('canvas');
 const opts={alpha:true,antialias:true,premultipliedAlpha:true,powerPreference:'low-power'};
 const gl=source.getContext('webgl2',opts)||source.getContext('webgl',opts);
 if(!gl)return;
 const renderer=new THREE.WebGLRenderer({...opts,canvas:source,context:gl});
 renderer.setSize(304,361,false);
 const scene=new THREE.Scene();
 const camera=new THREE.OrthographicCamera(-69.05,69.05,84,-80,1,1000);
 camera.position.set(0,112,450);
 camera.lookAt(0,74,0);
 const hemi=new THREE.HemisphereLight(0xfff5f4,0xe3d9ff,1.6);
 scene.add(hemi);
 function sun(color,intensity,x,y,z){
   const light=new THREE.DirectionalLight(color,intensity);
   light.position.set(x,80+y,z);
   light.target.position.set(0,80,0);
   scene.add(light,light.target);
   return light;
 }
 const key=sun(0xfff1dc,2.15,-100,148,146);
 sun(0xffeade,.6,38,0,140);
 sun(0xc5dcff,2.9,120,90,-125);
 key.castShadow=true;
 Object.assign(key.shadow.camera,{left:-86,right:86,top:86,bottom:-86,near:80,far:420});
 key.shadow.camera.updateProjectionMatrix();
 key.shadow.mapSize.set(512,512);
 key.shadow.normalBias=1;
 key.shadow.bias=-.0007;
 key.shadow.radius=3.5;
 renderer.shadowMap.enabled=true;
 renderer.shadowMap.type=THREE.PCFShadowMap;
 const mats=new Map(),geos=new Map();
 function material(color,gloss){
   const k=color+'/'+gloss;
   if(!mats.has(k))mats.set(k,new THREE.MeshStandardMaterial({
     color,roughness:Math.max(.2,.82-gloss*.65),metalness:.025
   }));
   return mats.get(k);
 }
 function cached(k,make){
   if(!geos.has(k))geos.set(k,make());
   return geos.get(k);
 }
 function mesh(parent,g,color,gloss,x,y,z){
   const m=new THREE.Mesh(g,material(color,gloss));
   m.position.set(x,y,z);
   m.castShadow=m.receiveShadow=true;
   parent.add(m);
   return m;
 }
 function group(parent){
   const item=new THREE.Group();
   if(parent)parent.add(item);
   return item;
 }
 function ball(parent,color,x,y,z,rx,ry=rx,rz=rx,gloss=.24){
   const n=rx>18?36:rx<4?12:22;
   const g=cached('sphere'+n,()=>new THREE.SphereGeometry(1,n,Math.ceil(n*.7)));
   const item=mesh(parent,g,color,gloss,x,y,z);
   item.scale.set(rx,ry,rz);
   return item;
 }
 function box(parent,color,x,y,z,w,h,d,r=1,gloss=.24){
   const g=cached(['box',w,h,d,r].join(','),()=>{
     const detail=7,geometry=new THREE.BoxGeometry(1,1,1,detail,detail,detail);
     const {position,normal}=geometry.attributes;
     const radius=Math.min(w/2,h/2,d/2,r);
     const half=new THREE.Vector3(w,h,d).multiplyScalar(.5).subScalar(radius);
     const a=new THREE.Vector3(),p=new THREE.Vector3();
     for(let j=0;j<position.count;j++){
       a.fromBufferAttribute(position,j);
       p.set(Math.sign(a.x)*half.x,Math.sign(a.y)*half.y,Math.sign(a.z)*half.z);
       const q=1/(2*detail);
       a.set(Math.sign(a.x)*Math.max(0,Math.abs(a.x)-q),Math.sign(a.y)*Math.max(0,Math.abs(a.y)-q),Math.sign(a.z)*Math.max(0,Math.abs(a.z)-q)).normalize();
       p.addScaledVector(a,radius);
       position.setXYZ(j,p.x,p.y,p.z);
       normal.setXYZ(j,a.x,a.y,a.z);
     }
     return geometry;
   });
   return mesh(parent,g,color,gloss,x,y,z);
 }
 function tube(parent,color,points,r,gloss=.24){
   const path=group(parent);
   const g=cached('line'+JSON.stringify(points)+':'+r,()=>{
     const pts=points.map(p=>new THREE.Vector3(...p));
     const line=pts.length===2?new THREE.LineCurve3(...pts):new THREE.CatmullRomCurve3(pts);
     return new THREE.TubeGeometry(line,Math.max(2,(points.length-1)*5),r,8,false);
   });
   mesh(path,g,color,gloss,0,0,0);
   for(const end of [points[0],points[points.length-1]])ball(path,color,...end,r,r,r,gloss);
   return path;
 }
 const kit={ball,box,tube,group};
 function model(look,mode) {
   const rig=group();
   const {head,eyes}=window.qcHead3D(kit,look,mode);
   const {body,armL,armR,legL,legR}=window.qcBody3D(kit,look,mode);
   const pivot=group();
   pivot.add(body,head);
   pivot.position.y=-70;
   const center=group();
   center.position.y=70;
   center.add(pivot);
   rig.add(center);
   head.position.set(0,98,0);
   const arms=[armL,armR],legs=[legL,legR];
   const base=arms.map(a=>a.rotation.z);
   const press=window.staffKit?.press(kit,rig,armR,head,mode);
   function pose(t,angle){
     const cycle=Math.sin(t*5), bounce=Math.max(0,Math.sin(t*4.8));
     const joy=mode==='happy'||mode==='cheer',dancing=mode==='dance',jump=mode==='jump',sad=mode==='sad',hi=mode==='wave';
     const flight=jump?bounce*(2-bounce):0;
     rig.position.y=flight*5+(joy?4*bounce:0);
     rig.rotation.y=angle+(dancing ? .32*cycle:.055*Math.sin(t*2));
     rig.rotation.z=dancing ? .115*cycle:0;
     head.rotation.z=sad?-.14:hi?-.12+.05*cycle:.04*Math.sin(t*3);
     head.rotation.x=sad ? .22+.06*Math.sin(t*3):joy?-.13:-.025+.018*cycle;
     if(eyes)eyes.scale.y=(t%4.2>4.01&&t%4.2<4.15) ? .08:1;
     for(let i=0;i<2;i++){
       const side=i?1:-1,arm=arms[i],leg=legs[i];
       const raise=joy?1.45+.35*cycle:jump?1.65*flight:hi&&i?1.67+.35*Math.sin(t*8):dancing ? .87+.78*side*cycle:sad?-.1:.025*Math.sin(t*2);
       arm.rotation.z=base[i]+side*raise;
       arm.position.z=3+9*THREE.MathUtils.smoothstep(raise,.2,.8);
       arm.rotation.x=-.12-Math.max(0,raise)*.44;
       leg.rotation.z=side*(.16*flight+(dancing ? .14:.02));
       leg.rotation.x=dancing ? .42*side*cycle:.26*flight;
     }
     if(mode==='float'){
       const glide=mode==='float',phase=t*Math.PI*2/(glide?3.6:2.4);
       const swing=Math.sin(phase),beat=Math.cos(phase*2),rise=(1-Math.cos(phase))*.5;
       const air=rise*rise*(3-2*rise);
       rig.position.y=glide?10*air-1.6*beat:1.4*(1-beat);
       rig.position.x=(glide?3:6)*swing;
       rig.rotation.y=angle+(glide?.33:.22)*Math.sin(phase-.32);
       rig.rotation.z=(glide?.065:-.045)*swing;
       body.rotation.z=(glide?.035:-.06)*swing;
       head.position.x=-Math.sin(body.rotation.z)*94;
       head.rotation.z=(glide?-.12:.14)*Math.sin(phase-.55);
       head.rotation.x=glide?-.12*air:.08*Math.cos(2*phase-.6);
       head.rotation.y=.12*Math.sin(phase-.54);
       for(let i=0;i<2;i++){
         const side=i?1:-1,arm=arms[i],leg=legs[i];
         const step=Math.max(0,-side*swing)**2;
         const spread=glide?.23+air*1.08+.18*Math.sin(phase*2+side*.55):.54+.49*side*Math.sin(phase-.38);
         arm.rotation.z=base[i]+side*spread;
         arm.rotation.x=glide?-.3+.32*air:-.48+.36*side*Math.cos(phase);
         arm.position.z=glide?4:6+3*side*Math.cos(phase);
         leg.rotation.z=side*(glide?.055+.20*air:.03+.20*step);
         leg.rotation.x=glide?air*(.36+side*.42*Math.cos(phase*2)):-.55*step;
         leg.position.y=32+(glide?air*(2+side*1.8*swing):step*3);
       }
     }
     if(mode==='sway'){
       const p=t*Math.PI/1.45, weight=Math.sin(p);
       rig.position.set(4*weight,-1.7*Math.cos(p)**2,0);
       rig.rotation.set(0,angle+.16*Math.sin(p-.35),-.072*weight);
       body.rotation.z=0;
       head.position.x=0;
       head.rotation.set(.035*Math.cos(2*p),.13*Math.sin(p-.45),.09*Math.sin(p-.65));
       legs.forEach((leg,i)=>{
         const side=i?1:-1, free=Math.max(0,-side*weight)**2;
         leg.rotation.set(-.42*free,0,.13*weight+side*.12*free);
         leg.position.y=32+4*free;
         arms[i].rotation.z=base[i]+side*(.42+.37*side*Math.sin(p-.62));
         arms[i].rotation.x=-.42+.32*side*Math.cos(p);
       });
     }
     if(['flip','spin','star'].includes(mode)){
       const flip=mode==='flip',spin=mode==='spin';
       const phase=(t%2.8)/2.8;
       const u=THREE.MathUtils.clamp((phase-.18)/.48,0,1);
       const arc=4*u*(1-u), tuck=Math.sin(Math.PI*u)**2;
       const dip=(start,len)=>Math.sin(Math.PI*THREE.MathUtils.clamp((phase-start)/len,0,1))**2;
       const bend=dip(0,.18)+.76*dip(.66,.16);
       const turn=2*Math.PI*u*u*(3-2*u);
       rig.position.y=(flip?16:9)*arc-6*bend;
       rig.rotation.y=angle+(spin?turn:0);
       center.rotation.x=flip?-turn:0;
       center.scale.setScalar(1-(flip?.26:.10)*arc);
       center.scale.y*=1-.09*bend;
       head.rotation.x=.18*bend+.24*tuck;
       for(let i=0;i<2;i++){
         const side=i?1:-1;
         arms[i].rotation.z=base[i]+side*arc*(flip?.62:spin?(i?1.95:.86):1.66);
         arms[i].rotation.x=.64*bend-(flip?1.28:.35)*tuck;
         legs[i].rotation.x=-.38*bend+(flip?-1.38:spin&&i?.98:0)*arc;
         legs[i].rotation.z=side*arc*(flip?.21:spin?.14:.74);
       }
     }
     if(press)press(t);
     return rig.position.y;
   }
   return {rig,pose};
 }
 const stills=new Map();
 const items=new Map(), reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let raf=0,disabled=false;
 function requestFrame(){
   if(!raf&&!disabled&&!document.hidden)raf=requestAnimationFrame(draw);
 }
 function fail(){
   disabled=true;cancelAnimationFrame(raf);
   observer.disconnect();viewport.disconnect();
   for(const {canvas,el} of items.values()){
     canvas.remove();

   }
   root.querySelectorAll('.qc-model-ready').forEach(node=>node.classList.remove('qc-model-ready'));
   items.clear();stills.clear();renderer.dispose();
 }
 function render(item,time){
   const {el,canvas,ctx,mode,look}=item;
   const seconds=!item.moving||reduced.matches ? .3:(time-item.epoch)*.001;
   const turn=el.closest('[data-yaw]');
   const yaw=turn?Number(turn.dataset.yaw)||0:item.yaw;
   const key=!item.moving ? el.dataset.qcLook+'/'+mode : null;
   if(key && stills.has(key)){
     if(stills.get(key)!==canvas){ctx.clearRect(0,0,304,361);ctx.drawImage(stills.get(key),0,0,304,361)}
     if(!canvas.parentNode)el.before(canvas);
     item.last=time;item.dirty=false;
     return;
   }
   const fig=item.model||(item.model=model(look,mode));
   const lift=fig.pose(seconds,yaw);
   scene.add(fig.rig);
   renderer.render(scene,camera);
   scene.remove(fig.rig);
   ctx.clearRect(0,0,304,361);
   ctx.save();
   ctx.translate(152,338);
   ctx.scale(1-lift*.016,.18);
   const shade=ctx.createRadialGradient(0,0,2,0,0,99);
   shade.addColorStop(0,'rgba(36,19,52,.44)');shade.addColorStop(1,'rgba(36,19,52,0)');
   ctx.fillStyle=shade;ctx.fillRect(-104,-104,208,208);ctx.restore();
   ctx.drawImage(source,0,0);
   if(window.staffKit)staffKit.glass(ctx,mode,seconds,yaw);
   if(key){
     if(stills.size>=48)stills.delete(stills.keys().next().value);
     stills.set(key,canvas);
   }
   if(!canvas.parentNode){
     el.before(canvas);
     turn?.classList.add('qc-model-ready');
   }
   item.last=time;
   item.dirty=false;
   if(!item.moving)item.model=null;
 }
 function draw(time){
   raf=0;
   if(document.hidden||disabled)return;
   let again=false,budget=4;
   try{
     const frameStarted=performance.now();
     for(const item of Array.from(items.values()).sort((a,b)=>a.last-b.last)){
       if(!item.visible||!item.el.isConnected)continue;
       const animate=item.moving&&!reduced.matches;
       if(!animate&&!item.dirty)continue;
       if(animate)again=true;
       if(!budget||performance.now()-frameStarted>22){again=true;continue}
       if(!item.dirty&&time-item.last<item.interval)continue;
       render(item,time);budget--;
     }
   }catch(error){console.warn('3D preview',error);fail();return}
   if(again)requestFrame();
 }
 const viewport=new IntersectionObserver(entries=>{
   for(const {target,isIntersecting} of entries){
     const item=items.get(target);
     if(item){item.visible=isIntersecting;if(!isIntersecting)item.model=null;}
   }
   requestFrame();
 },{rootMargin:'90px'});
 function track(el){
   if(items.has(el)||el.closest('.qd-sample'))return;
   const canvas=document.createElement('canvas');
   const moving=!!el.closest('.qd-display,.qs-winner,#pq-mini');
   const compact=!!el.closest('.qs-extra,#pq-mini');
   const size=moving&&!compact?1:.5;
   canvas.width=304*size;canvas.height=Math.ceil(361*size);canvas.className='qc-model';canvas.setAttribute('aria-hidden','true');
   const ctx=canvas.getContext('2d');
   if(!ctx)return;
   ctx.scale(size,size);
   const look=JSON.parse(el.dataset.qcLook),mode=el.dataset.qcMode;
   const interval=compact?(mode==='idle'?120:75):49;
   items.set(el,{canvas,ctx,el,look,mode,moving,interval,dirty:true,last:0,epoch:performance.now(),yaw:look.top%2 ? .16:-.16});
   viewport.observe(el);
 }
 function scan(){
   for(const [el,item] of items){
     if(!el.isConnected){
       viewport.unobserve(el);
       item.canvas.remove();
       items.delete(el);
     }
   }
   root.querySelectorAll('svg[data-qc-look]').forEach(track);
   requestFrame();
 }
 const observer=new MutationObserver(changes=>{
   if(changes.some(c=>[...c.addedNodes,...c.removedNodes].some(n=>n.nodeType===1&&n.tagName!=='CANVAS')))scan();
 });
 observer.observe(root,{subtree:true,childList:true});
 source.addEventListener('webglcontextlost',fail);
 document.addEventListener('visibilitychange',requestFrame);
 reduced.addEventListener('change',()=>{for(const v of items.values())v.dirty=true;requestFrame()});
 window.Quiz3D={turn(container,angle){
   const item=items.get(container.querySelector('svg[data-qc-look]'));
   if(item){item.yaw=angle;item.dirty=true;requestFrame()}
 }};
 scan();
})();
