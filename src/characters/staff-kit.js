(()=>{
const k=window.staffKit;
k.colors=[['#171921','#101019','#393b46'],['#fffcf6','#888891','#202334'],['#444c59','#323745','#677181'],['#cba67d','#906a46','#e4c6a8'],['#dadfe9','#768899','#fcfdff'],['#17294b','#101833','#304e78'],['#eaa7ad','#aa546a','#fff3e4'],['#723955','#462039','#edaac2']];
k.jacket=i=>`<path d="M43 84H85L87 118H41Z" fill="${k.colors[i][0]}" stroke="#222434" stroke-width="2"/><path d="M53 84H75L64 109Z" fill="white"/><path d="M54 83L46 90L52 93L49 96L64 110Z M74 83L82 90L76 93L79 96L64 110Z" fill="${k.colors[i][2]}" stroke="#222434"/>${i===0?'<path fill="#df2929" d="M60 85H68L66 90L68 101L64 105L60 101L62 90Z"/>':i===1?'<path fill="#191622" d="M56 86L64 89L72 86V95L64 92L56 95Z"/>':i>=4?k.badge:''}`;
k.pin=body=>{
 if(!k.logo){
  k.logo=new THREE.TextureLoader().load(k.badge.match(/href="([^"]+)/)[1]);
  k.logo.colorSpace=THREE.SRGBColorSpace
 }
 const pin=new THREE.Mesh(new THREE.PlaneGeometry(10,11),new THREE.MeshBasicMaterial({map:k.logo,transparent:true}));
 pin.position.set(11,48,19);body.add(pin)
};
const text=m=>m==='dismiss'?'ОТЧИСЛЕН':m==='excellent'?'ОТЛИЧНО':'';
const color=m=>m==='dismiss'?'#ca3138':'#06775b';
const style=document.createElement('style');
style.textContent=`.staff-imprint{position:absolute;bottom:15%;left:6%;width:88%;text-align:center;transform:rotate(-9deg);font:900 12px system-ui;letter-spacing:.06em;background:#fff9eaed;border:2px solid;border-radius:4px;pointer-events:none}.qc-model~.staff-imprint{display:none}.qd-display .staff-imprint{font-size:clamp(12px,2vw,25px)}@media(prefers-reduced-motion:no-preference){.staff-imprint{animation:ink-stamp 3.4s infinite}@keyframes ink-stamp{0%,35%,100%{opacity:0}37%,83%{opacity:1}}}`;
document.head.append(style);
k.print=m=>text(m)?'<span class="staff-imprint" style="color:'+color(m)+'">'+text(m)+'</span>':'';
const smooth=x=>(x=Math.min(1,Math.max(0,x)),x*x*(3-2*x));
const phase=t=>matchMedia('(prefers-reduced-motion: reduce)').matches?.65:(t%3.4)/3.4;
k.press=({group,box,ball},rig,arm,head,m)=>{
 if(!text(m))return;
 const seal=group(rig);
 ball(seal,'#713428',0,0,0,6,6,10,.75);
 box(seal,'#422b35',0,0,9,6,6,12,2);
 box(seal,'#432638',0,0,16,34,13,5,2);
 box(seal,color(m),0,0,19,32,11,2,1);
 const palm=arm.children[0];
 return t=>{
  const u=phase(t),push=smooth((u-.22)/.14)-smooth((u-.41)/.18),wind=Math.sin(Math.min(1,u/.34)*Math.PI);
  rig.rotation.y-=.15*wind;rig.position.y=-2*wind;
  head.rotation.x=.09*wind-.08*push;head.rotation.z=.09*wind;
  arm.rotation.order='YXZ';arm.rotation.set(-.37-1.06*push-.18*wind,-.47*push,0,'YXZ');
  arm.position.z=4+8*push;palm.rotation.z=.35*(1-push);
  const point=new THREE.Vector3(0,-29,1.3);
  rig.worldToLocal(palm.localToWorld(point));
  seal.position.copy(point);seal.position.z+=4;
  seal.rotation.set(.5*(1-push),.28*(1-push),.15);
  seal.scale.setScalar(.9+1.32*push);
 }
};
k.glass=(ctx,m,t,yaw)=>{
 if(!text(m))return;
 const u=phase(t);
 if(u<.36||u>.96||Math.cos(yaw)<.5)return;
 ctx.save();ctx.translate(155,235);ctx.rotate(-.15);
 ctx.globalAlpha=1-smooth((u-.81)/.15);
 const z=.86+.14*smooth((u-.36)/.06);ctx.scale(z,z);
 ctx.fillStyle='#fff8eadd';ctx.fillRect(-123,-32,246,64);
 ctx.strokeStyle=ctx.fillStyle=color(m);ctx.lineWidth=5;ctx.strokeRect(-120,-30,240,60);
 ctx.lineWidth=1.5;ctx.strokeRect(-113,-23,226,46);
 ctx.font='900 34px sans-serif';ctx.textAlign='center';ctx.fillText(text(m),0,12,211);
 ctx.restore()
};
window.staffSave=async({look})=>{
 const {top,motion,...rest}=look;
 const r=await fetch('/account-ui/staff-style',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({save:true,look:{...rest,suit:top,move:k.moves.indexOf(motion),stamp:Number(motion==='dismiss')}})});
 if(!r.ok)throw Error('Не удалось сохранить образ');
};
})();
