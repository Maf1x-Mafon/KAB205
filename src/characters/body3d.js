// Coordinates use the viewer's left and right. Each animated pivot stays at
// zero rotation; the resting angle is built into the pieces beneath it.
window.qcBody3D = function qcBody3D(kit, o, motion) {
  'use strict';
  const {group, ball, box, tube} = kit;
  if(window.staffKit)o={...o,pants:o.pants>=5?o.pants+3:o.pants,shoes:o.shoes>=5?o.shoes+4:o.shoes};const body = group();
  const skin = ['#ffcea4','#ffe3c9','#efb67e','#ce855a','#a65d43','#754036'][o.skin];
  const [base, dark, light] = window.staffKit?staffKit.colors[o.top]:[
    ['#8960e8','#5336ae','#bba2ff'],['#189894','#0f6368','#80ebd1'],
    ['#ff8536','#cd452c','#ffc563'],['#ffd343','#f59026','#fff292'],
    ['#314679','#202c52','#6482b4'],['#fb729c','#c43769','#ffabc3'],
    ['#30354f','#171f34','#baee69'],['#fff6e5','#a9b2ce','#334d89'],['#11cdb0','#075f60','#afffed'],['#efac21','#965610','#fff5bb'],['#eaa7ad','#aa546a','#fff3e4'],['#723955','#462039','#edaac2'],["#66cdb0", "#287a66", "#d5fff0"],["#ae355b", "#622240", "#ffb8cc"],["#d5e7f5", "#6b8eac", "#ffffff"],["#ffd25a", "#bf7d20", "#fff4b0"],["#a68add", "#64508f", "#e2d4ff"],["#ece5f1", "#a49ab6", "#ffffff"],["#4f4b91", "#27234d", "#b4acff"],["#508c60", "#254e36", "#bfe9b3"],["#ee8e43", "#a64c22", "#ffe1aa"],["#83c6de", "#3d738f", "#e0faff"],["#e5797d", "#96414d", "#ffe2d2"],["#e9b9da", "#9f7197", "#fff2ff"],["#b28b72", "#675044", "#ead3ba"],["#414a5f", "#202836", "#a8c5e5"],["#ddd95c", "#8c9134", "#fffbb5"],["#3db49c", "#216f67", "#b2f5d7"],["#7365ac", "#403765", "#d0c2f4"],["#cdb686", "#8f744c", "#fff3cf"],["#53c6c8", "#26797f", "#c8ffff"],["#9e4960", "#5e2b40", "#f6adc1"],["#33dbbc", "#1c7262", "#b3f9ec"], ["#db8b33", "#72491c", "#f9d8b3"], ["#5a33db", "#301c72", "#c3b3f9"], ["#3cdb33", "#21721c", "#b7f9b3"], ["#db336d", "#721c3a", "#f9b3cb"], ["#339edb", "#1c5372", "#b3e0f9"], ["#cfdb33", "#6c721c", "#f4f9b3"], ["#b533db", "#5f1c72", "#e9b3f9"], ["#33db84", "#1c7246", "#b3f9d5"], ["#db5333", "#722d1c", "#f9c0b3"], ["#3344db", "#1c2572", "#b3baf9"], ["#75db33", "#3e721c", "#cef9b3"], ["#db33a6", "#721c57", "#f9b3e3"], ["#33d7db", "#1c7072", "#b3f7f9"], ["#dbae33", "#725b1c", "#f9e6b3"], ["#7d33db", "#421c72", "#d1b3f9"], ["#33db4c", "#1c7229", "#b3f9bd"], ["#db334b", "#721c28", "#f9b3bd"], ["#337cdb", "#1c4172", "#b3d1f9"], ["#addb33", "#5a721c", "#e6f9b3"], ["#d733db", "#701c72", "#f7b3f9"], ["#33dba6", "#1c7257", "#b3f9e3"], ["#db7533", "#723e1c", "#f9ceb3"], ["#4433db", "#251c72", "#bab3f9"], ["#52db33", "#2c721c", "#c0f9b3"], ["#db3383", "#721c45", "#f9b3d4"], ["#33b4db", "#1c5e72", "#b3e9f9"], ["#dbd033", "#726c1c", "#f9f4b3"], ["#9f33db", "#531c72", "#e0b3f9"], ["#33db6e", "#1c723a", "#b3f9cb"], ["#db3d33", "#72211c", "#f9b7b3"]
    ,...window.QuizWardrobeRewards.top.map(x=>x.colors)
  ][o.top];
  const [cloth, seam] = [
    ['#39456d','#222745'],['#558ee2','#345eaa'],['#8ca069','#526643'],
    ['#363449','#202038'],['#c799f0','#8755bb'],['#39786b','#164a46'],['#302848','#baff38'],['#343a83','#7af3e4'],['#faf0e2','#dcc3cc'],['#343046','#211c32'],...window.QuizWardrobeRewards.pants.map(x=>x.colors.slice(0,2))
  ][o.pants];
  const shoe = ['#fff9e9','#344b84','#ff5756','#4ec894','#fe92b0','#65d6fe','#ff7246','#f5b718','#ca8b23','#a63857','#31293d',...window.QuizWardrobeRewards.shoes.map(x=>x.colors[0])][o.shoes];
  const gameTop=window.QuizWardrobeRewards.top.find(x=>x.index===o.top);
  const styles=Object.fromEntries(['top','pants','shoes'].map(part=>[part,window.QuizWardrobeRewards[part].find(x=>x.index===o[part])?.style??o[part]]));o={...o,...styles};
  const cream = '#fffaf1', ink = '#2b2039';
  const sides = [-1,1];
  function band(parent, color, y, w, h, d) {
    // Compress a deep rounded volume to make ribbing that follows the limb
    // on the sides too, including in the rotating preview.
    const size = Math.min(w,d)*.82;
    const rim = box(parent,color,0,y,0,w,size,d,size*.46);
    rim.scale.y *= h/size;
    return rim;
  }

  function leg(s) {
    const hip = group(body);
    hip.position.set(11*s,32,0);
    box(hip,cloth,0,-10.5,0,18.9,26,20,6.7);
    const trim = ['#7080a3','#a7d7ff',seam,seam,'#ffdaff','#acebb5','#baff38','#7af3e4',seam,seam][o.pants];
    band(hip,trim,-17,19.1,o.pants===1 ? 4.4 : 2.8,20.2);
    if (o.pants===1) {
      tube(hip,trim,[[5*s,-4,9.3],[5*s,-9,9.45],[5*s,-14,9.2]],.65);
    } else if (o.pants===2||o.pants===5) {
      box(hip,seam,4*s,-9,9.1,10.6,9.4,3.4,1.6);
      box(hip,'#cfda99',4*s,-7.2,10.7,9,1.6,1.6,.74);
    } else if (o.pants===3||o.pants===6) {
      box(hip,o.pants===6?trim:'#f3eada',7.2*s,-9,8,2.7,13.5,2,1);
    } else if (o.pants===4||o.pants===7) {
      band(hip,trim,-11.8,19.1,2.6,20.2);
    }
    const foot = group(hip);
    foot.position.set(s*.9,-32,2.1);
    foot.rotation.y = .14*s;
    // Rounded outsole, upper, tongue, toe cap and two sewn laces.
    if(o.shoes>=9){
      box(foot,ink,0,2,1,20,4,27,1.9);
      box(foot,shoe,0,6,2,20,9,26,4);
      if(o.shoes===10){
        box(foot,shoe,0,11,-1,20,15,21,4);
        box(foot,'#efc067',0,16,10,15,2,2,1);
      }else{
        for(const a of sides)ball(foot,'#ffc688',a*3.4,10,10,4,2,2.7);
        ball(foot,cream,0,10,10,2,2.5,3);
      }
      return hip;
    }
    if(o.shoes===8){
      box(foot,'#231e25',0,.65,1.1,20.8,1.9,27, .9);
      for(const k of [-1,1]){
        tube(foot,'#ffe599',[[9.8*k,6,7],[10*k,7,1],[9.6*k,10,-7]],.67);
        for(const z of [-4,2,6]) box(foot,'#6f4114',9.95*k,9,z,.55,1.8,1.8,.22).rotation.x=.785;
      }
      for(const x of [-4,0,4])box(foot,'#ffdf76',x,7,14.19,.0+1.7,1.7,.6,.24).rotation.z=.785;
    }
    box(foot,o.shoes===8?'#614038':cream,0,2.2,1.1,20.6,4.4,26.8,2.1,.32);
    box(foot,shoe,0,7.8,1,20,11.2,25.6,5.4,o.shoes===8?.84:.3);
    ball(foot,shoe,0,11,4.5,7.8,3.2,6.7,.32);
    ball(foot,shoe,0,7,8.7,9.6,4.7,5.6,.35);
    const lace = o.shoes>=5?['#25427f','#651d57','#45260c','#fffbeb'][o.shoes-5]:o.shoes ? cream : '#757699';
    for (const [y,z] of [[13.5,7.8],[11.8,10.4]]) {
      tube(foot,lace,[[-5,y-.9,z-.6],[0,y+.2,z+.15],[5,y-.9,z-.6]],.88);
    }
    return hip;
  }

  function arm(s) {
    const pivot = group(body);
    pivot.position.set(s*18,60,0);
    const sleeve = group(pivot);
    sleeve.rotation.z = s*.43;
    sleeve.rotation.x = -.16;
    sleeve.position.set(2.5*s,-.9,.7);
    const fabric = window.staffKit?base:[base,cream,base,'#ffecc2',base,base,base,base,base,base,base,base][o.top<12?o.top:{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6}[o.top]];
    const cuff = [dark,base,dark,base,light,dark,light,light,dark,light,light,light][o.top<12?o.top:{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6}[o.top]];
    if (!window.staffKit&&o.top===2) {
      for (const y of [-1.1,-10.3,-19.5]) {
        box(sleeve,base,0,y,0,16.7,13.2,17.2,6.4,.33);
      }
    } else {
      box(sleeve,fabric,0,-10.1,0,14.7,31,16,7.1);
      if (!window.staffKit&&o.top===3) {
        box(sleeve,base,0,-3.5,0,15.7,18.2,17,7.5);
        band(sleeve,dark,-10.5,15,3.4,16.7);
      }
      if (o.top===7) {
        for (const y of [-7.7,-15.7]) band(sleeve,light,y,15,3,16.4);
      }
    }
    band(sleeve,cuff,-23.6,13.9,4.6,15);
    ball(sleeve,skin,0,-29,1.3,6.4,7,6.4);
    ball(sleeve,skin,-4.1*s,-27.6,5.6,2.95,3.7,3);
    return pivot;
  }

  // The neck reaches into the head so nods and turns keep a clean silhouette.
  ball(body,skin,0,64,0,9.7,10.6,9);
  box(body,cloth,0,31,0,39,12,22,5.8);
  if (!window.staffKit&&o.top===2) {
    box(body,dark,0,46,0,41,33,28,8);
    for (const y of [36,46.5,57]) box(body,base,0,y,0,45,13.4,32,6.5,.32);
  } else {
    box(body,base,0,46.5,0,43,34,30,10);
  }
  band(body,dark,32.1,41.6,6.8,29.2);
  const chest = (color,x,y,z,w,h,d,r,angle=0) => {
    const obj = box(body,color,x,y,z,w,h,d,r);
    obj.rotation.z=angle;
    return obj;
  };
  if(o.pants>=8){
    const plum=o.pants===8;
    for(let i=0;i<6;i++) band(body,(!plum&&[3,5].includes(i))?'#f0d9ab':plum?'#753866':'#304568',31-2.4*i,43+2.2*i,3.6,31+i);
    for(const x of [-15,-5,5,15])chest(plum?'#dc91bc':'#9ecad9',x,23,17,1.7,12,2,.8,x*.012);
  }
  switch(window.staffKit?4:({...{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6},8:0,9:6})[o.top]??o.top) {
    case 10:
    case 11:
      for(const s of sides)chest(light,6*s,55,15,6,17,2,1,-s*.62);
      if(o.top===10){
        for(const s of sides)ball(body,dark,s*5,54,18,6,4,2);
        ball(body,'#ffc75b',0,54,20,3,3,2);
      }else for(const y of [36,42,48])ball(body,cream,0,y,16,2,2,1.7);
      break;
    case 0:
      ball(body,dark,0,61,-3,22.8,7.4,15.8);
      for (const s of sides) {
        ball(body,base,s*10,60,6.7,12.3,5.3,9.3).rotation.z=s*.18;
        const end = s<0 ? 46.7 : 49;
        tube(body,cream,[[s*6.2,59.5,15],[s*6.9,54,15.6],[s*6.4,end,15.9]],.96);
        ball(body,light,s*6.4,end,16,1.25,1.7,1.25,.4);
      }
      chest(dark,0,39.3,14.3,24,8.6,4,2);
      chest(light,0,43,16,17.5,1.6,1.4,.6);
      break;
    case 1:
      band(body,cream,33.2,42,2.1,30);
      chest(cream,0,46,14.9,2.4,27,2,1);
      ball(body,cream,-9,49,15,5.6,5.6,1.5);
      ball(body,'#ffda5e',-9,49,16,4.8,4.8,1.4);
      for (const x of [-10.7,-7.4]) chest(ink,x,49,17.4,1.45,4.4,1.2,.55,-.35);
      chest(dark,11,41,15,2.5,8,2.1,1,.66);
      break;
    case 2:
      ball(body,dark,0,62,0,15.4,4,12.7);
      chest(ink,0,46.2,15.8,3.5,30.6,2.5,1.2);
      chest(cream,0,55,17.2,2.2,7.7,1.4,.65);
      for (const y of [47.5,58]) chest(light,-10,y,16,10,1.6,1.6,.77);
      break;
    case 3:
      ball(body,ink,0,46.6,14.6,10.1,10.1,1.9);
      ball(body,'#ffb12f',0,46.6,15.6,9,9,2);
      for (const s of sides) ball(body,ink,3.3*s,48.8,17.5,1.1,1.7,1);
      tube(body,ink,[[-3.7,44.2,17.4],[0,42.6,17.4],[3.7,44.2,17.4]],.95);
      break;
    case 4:
      chest(cream,0,52,14,15,17.8,3.5,1.7);
      if(!window.staffKit||o.top===0){
      chest('#e4544a',0,49,16.2,5,15.7,2,1);
      chest('#e4544a',0,57.6,16.1,5.6,5.6,3,1,.785);
      }else if(o.top===1){
        for(const s of sides)ball(body,ink,s*3.3,54,18,3.8,3.2,1.7);
        ball(body,ink,0,54,19,2.1);
      }else if(o.top>=4){staffKit.pin(body)}
      for (const s of sides) {
        chest(base,s*10.6,48,14.4,11,25,3.5,1.7,-s*.44);
        chest(light,s*6.9,49.2,16.5,4.6,22,2,1,-s*.48);
        chest(light,s*11.6,54.4,16.1,7,5,2.8,1.35,s*.36);
      }
      ball(body,'#ffde82',0,36.7,15.5,1.8,1.8,1.3,.5);
      break;
    case 5:
      chest(cream,0,44.7,15.2,13.1,13.1,4.6,2,.785);
      for (const s of sides) ball(body,cream,4.65*s,49.45,15.2,5.85,5.85,2.55);
      chest(light,0,34,14.5,31,2.1,1.9,.92);
      break;
    case 6:
      chest(light,1.4,52,15.3,6.9,12.2,2.6,1.25,-.58);
      chest(light,0,46.5,15.3,14,3.9,2.6,1.25);
      chest(light,-1.7,41.8,15.3,5.1,12.5,2.6,1.25,-.65);
      for (const s of sides) chest(light,s*14,51,14.6,2.2,10,2.2,1);
      break;
    case 7:
      for (const y of [38,46,54]) band(body,light,y,43.5,3.7,30.6);
      for (const s of sides) {
        chest('#eb5559',s*6.1,55.7,15,4.5,16.6,3,1.4,-s*.93);
        chest('#eb5559',s*2.1,47.7,16.3,4,8,2.8,1.3,s*.46);
      }
      ball(body,'#eb5559',0,51,16.2,3.1,3.3,2.4);
      break;
  }
  if(gameTop){
    box(body,dark,9,47,17,14,16,2,2);
    const game=Math.floor((gameTop.reward-600)/3),a=light;
    if(game===0)for(const [x,y] of [[5,44],[10,44],[10,49],[10,54]])box(body,a,x,y,18.5,4,4,1.4,.4);
    if(game===1){box(body,a,9,48,18.5,8,8,1.4,1,.785);ball(body,cream,9,48,20,1.7,1.7,1)}
    if(game===2){tube(body,a,[[4,44,19],[12,44,19],[12,49,19],[6,49,19],[6,54,19],[13,54,19]],1.5);ball(body,ink,13,54,20,.7,.7,.7)}
    if(game===3)for(const y of [44,50])tube(body,a,[[4,y+3,19],[9,y,19],[14,y+3,19]],1.3);
  }
  return {body,armL:arm(-1),armR:arm(1),legL:leg(-1),legR:leg(1)};
};
