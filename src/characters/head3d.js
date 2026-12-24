// All dimensions are local to the head. Front points along +Z.
window.qcHead3D = function (kit, o, motion) {
  'use strict';
  const {group, ball, box, tube} = kit;
  const head = group();
  const extraHat=window.QuizWardrobeRewards.hat.find(x=>x.index===o.hat);
  const covered=[1,2,3,6].includes(o.hat)||extraHat&&extraHat.style!==4;
  const both = [-1, 1];
  const skin = ['#ffcea4','#ffe3c9','#efb67e','#ce855a','#a65d43','#754036'][o.skin];
  const shade = ['#ed956f','#f0ae98','#cc794d','#a6513d','#803b35','#542a2a'][o.skin];
  const [hair, highlight, low] = [
    ['#362e45','#615773','#231f35'],['#814539','#b96747','#502c33'],
    ['#ffda84','#fff2b0','#dc853d'],['#ed703a','#ffaf52','#b33f28'],
    ['#995ad6','#db94ff','#6334a4'],['#279f9d','#65e1c6','#17626f']
  ][o.color];
  const ink='#261b32', ivory='#fff9eb';
  const happy=['excellent','happy','cheer','jump','dance'].includes(motion), sad=motion==='sad'||motion==='dismiss';
  const eyes = happy || sad ? null : group(head);
  if (eyes) eyes.position.y = -3;
  // Ellipsoid surface for details painted onto the face.
  const front = (x,y) => 30*Math.sqrt(Math.max(.001,1-(x/35)**2-(y/33)**2));
  const stroke = (c,xy,r,d=.4) => tube(head,c,xy.map(([x,y])=>[x,y,front(x,y)+d]),r);
  const toy = (c,x,y,z,rx,ry,rz,a=0,gloss=.24) => {
    const piece=ball(head,c,x,y,z,rx,ry,rz,gloss);
    piece.rotation.z=a;
    return piece;
  };
  if(o.gender===1)head.scale.set(.955,1,.985);
  ball(head,skin,0,0,0,35,33,30);
  for (const s of both) {
    if(o.hair!==1 && o.hair!==5) {
      toy(skin,s*34,-4,-1,6.5,8,5.5,-s*.2);
      toy(shade,s*35,-4,3,3.4,4.6,1.6,-s*.2);
    }
    const blush=toy(o.skin<3?'#ff9786':'#dc7465',s*21,-11,front(21,-11),5.8,2.8,.85);
    blush.rotation.set(.31,s*.58,0,'YXZ');
    if (eyes) {
      const eye=ball(eyes,ink,s*14,0,27.3,4.65,5.8,2.8,.88);
      eye.rotation.y=s*.36;
      ball(eyes,'#ffffff',s*14-1,2,29.7+s*.4,1.54,1.56,.9,.96);
      ball(eyes,'#c3abde',s*14+1.3,-2,29.67-s*.5,.74,.74,.58,.94);
    } else {
      stroke(ink,[[s*9,-4],[s*14,sad?-6:.3],[s*19,-4]],1.68);
    }
    if(o.gender===1){
      if(o.hair!==1&&o.hair!==5){
        toy('#aa6524',s*35,-11,3.8,3.3,3.4,2.5);
        toy('#ffcf56',s*35,-11,4.7,2.95,3,2.3,0,.85);
        toy('#fffbe1',s*35-.6,-10,6.7,.85,.8,.55)
      }
      if(eyes){
        tube(eyes,ink,[[s*15,3,28],[s*19,3.5,26],[s*21,6,24.5]],.95);
        tube(eyes,ink,[[s*17,1,27],[s*20,1.2,25],[s*22,3,24]],.9)
      }else stroke(ink,[[s*18,-3.8],[s*21,-2.6],[s*22,-1]],1);
    }
    const browY = o.glasses ? 10.3 : 7.5;
    stroke(low,[[s*10,browY+(motion==="dismiss"?3:sad?1:0)],[s*14,browY+(sad?-1:1)],[s*18,browY-(motion==="dismiss"?-5:sad?3:.6)]],1.22);
  }
  if (happy) {
    const smile=toy(ink,0,-15,front(0,-15),7.1,5,1.55);
    smile.rotation.x=.46;
    const tongue=toy('#ff7189',0,-17.5,front(0,-17.5)+1.2,4.3,1.9,.84);
    tongue.rotation.x=.48;
  } else {
    stroke(ink,[[-6,-14],[-3,sad?-11.6:-16.25],[0,sad?-11:-17],[3,sad?-11.6:-16.25],[6,-14]],1.35,.66);
    if(motion==='sad') {
      const tear=toy('#54bbff',-17,-11,front(17,-11)+1.2,2.45,3.5,2.1,-.14,.8);
      tear.rotation.y=-.36;
      toy('#e1fcff',-17.5,-10.5,front(17,-11)+3.25,.75,.95,.57);
    }
  }

  // Different volumes for each cut. Hats compress the top tufts.
  if (o.hair!==7) {
    toy(low,0,3,-8,36.2,34,26);
    toy(hair,0,20,-1,covered?33:35.2,covered?14:18.5,covered?28:30.1);
    for (const s of both) {
      toy(hair,s*(covered?30:31),covered?8:11,3,6,covered?12:16,covered?15:17,-s*.16);
      if(o.hair===1) {
        toy(hair,s*31,-4,-5,8.8,27,20,s*.08);
        toy(hair,s*21,-10,-17,14,25,14);
      } else if(o.hair===4) {
        toy('#ec5273',s*29,20,-7,10,10,12);
        toy(hair,s*33,22,-10,13.7,13.9,14);
        toy(highlight,s*36,27,1,4.9,1.7,1.6,-s*.68);
      } else if(o.hair===5) {
        toy(hair,s*26,-6,-11,13,31,15,-s*.16);
        for(let j=0;j<3;j++)toy(hair,s*(32+j%2*2),-4-j*12,-1-j*2,9.4+j,10,12,-s*.35);
        toy(hair,s*20,-22,-14,13,16,13);
      }
    }
    const tuft = (x,y,z,w,h,depth,angle) => covered
      ? toy(hair,x*.85,y-2,z*.93,w*.84,h,depth*.84,angle,.32)
      : toy(hair,x,y,z,w,h,depth,angle,.32);
    if (o.hair===0) {
      for(const [x,y,a] of [[-23,16,-.72],[-12,19,-.75],[1,20,-.42],[15,19,.54],[25,16,.68]]) {
        tuft(x,y,23-x*x*.012,8,12,8,a);
      }
      if(!covered)tuft(-5,32,6,6,10,6,.93);
    } else if(o.hair===1) {
      for(let i=-2;i<=2;i++)tuft(11*i,21,24-i*i*1.8,7.5,12,6.4,.12*i);
    } else if(o.hair===2) {
      for(let j=-3;j<=3;j++)tuft(j*9.4,18+Math.cos(j*2)*1.7,24-j*j,8.8,8.9,9,.15*j);
      if(!covered)for(let j=-2;j<=2;j++)tuft(j*11.5,30-Math.abs(j)*2,13,9.4,9,10,0);
    } else if(o.hair===3) {
      tuft(-7,22,23,23,10.8,8,.38);
      tuft(-17,16,23,14.3,6.8,7,.53);
      tuft(20,21,18,15,9,8,-.68);
      if(!covered)tube(head,highlight,[[-22,18,29],[-14,22,30.9],[-6,26,30.2]],1.2);
    } else if(o.hair===4 || o.hair===5 || o.hair>=8) {
      for (const s of both) {
        tuft(s*16,22,21,17,9.9,8,-s*.5);
        tuft(s*26,14,17,7,11,7,s*.27);
      }
    } else {
      for(let i=-2;i<=2;i++)tuft(i*9,23-Math.abs(i),22-i*i*1.7,7,14,8,-.52*i);
      if(!covered)for(const j of [-1,0,1])tuft(j*10,31,10,6,9,8,-.68*j);
    }
  }

  if(o.hair===8)for(const s of both){
    for(let i=0;i<5;i++)ball(head,hair,s*(33+i%2*3),-5-i*8,6,8-i*.65,7,8-i*.55);
    ball(head,'#ff7594',s*33,-41,6,5,3,5);
  }
  if(o.hair===9){
    ball(head,'#ff7594',16,24,-22,10,9,9);
    for(let i=0;i<6;i++)ball(head,hair,23+3*i,27-i*10,-27,14-i,15,14-i);
  }
  if(o.glasses) {
    const round=o.glasses===1, shades=o.glasses===3;
    tube(head,ink,[[-5,-3,32],[0,-1,32.5],[5,-3,32]],1.2);
    for(const s of both) {
      tube(head,ink,[[s*25,-2,29.5],[s*31,-1,20],[s*35,-1,3]],1.3);
      if(shades) {
        const lens=box(head,'#252339',s*15,-3,31,22,16,4,1.9,.84);
        lens.rotation.y=s*.17;
        tube(head,'#686492',[[s*15-5,-4,33.5+s*.8],[s*15+1,1,33.5-s*.2]],.95,.74);
      } else {
        const points=[];
        for(let i=0;i<=24;i++) {
          const a=i*Math.PI/12;
          const bend=v=>round?v:Math.sign(v)*Math.abs(v)**.45;
          const u=bend(Math.cos(a));
          points.push([s*(15+11*u),-3+ (round?10:8.8)*bend(Math.sin(a)),31-1.4*u]);
        }
        tube(head,ink,points,1.28,.57);
      }
    }
  }

  // Raised accessories keep their silhouettes when the figure turns.
  if(extraHat){
    const [main,edge,light]=extraHat.colors;
    if(extraHat.style===4){tube(head,edge,[[-40,0,0],[-34,28,0],[0,42,0],[34,28,0],[40,0,0]],4);for(const side of [-1,1]){toy(main,side*40,0,0,7,14,13);toy(light,side*45,0,3,3,9,10)}}
    else{toy(main,0,25,0,38,18,34);toy(edge,0,17,0,39,5,35);toy(light,0,15,extraHat.style===2?22:0,extraHat.style===2?36:44,3,extraHat.style===2?18:39);box(head,light,0,27,33,12,8,2,2)}
  }
  switch(o.hat) {
    case 1:
      toy('#e73353',0,22,-1,38,19.5,34);
      toy('#ff5361',0,16,0,40.7,7.2,36);
      toy(ivory,0,42,0,7.4,7.1,7.4);
      box(head,ivory,12,16,34.7,10,6,1.9,.88).rotation.y=.26;
      for(const j of [-1,0,1])tube(head,'#fc5f66',[[j*15,22,32.8-j*j*2.7],[j*12,31,29-j*j*2.1],[j*5,38,18]],1);
      break;
    case 2:
      toy('#3471ee',0,22,-1,38,18,34);
      toy('#70aeff',0,40,0,4,2,4);
      toy('#4285ff',3,15,24,36,3.1,18,-.03,.38).rotation.x=.07;
      tube(head,'#88ccff',[[0,18,32.3],[0,24,32.9],[0,31,28.55],[0,37,17.8],[0,39,10]],.81);
      toy('#ffd65a',12,25,30.1,4.4,5,1,.2,.48).rotation.y=.34;
      break;
    case 3:
      toy('#ffd050',0,25,0,37.5,16,32);
      toy('#e97726',0,21,0,39,7,34);
      toy('#ffdb63',0,16,0,44.6,5.8,39);
      break;
    case 4: {
      const arc=[[-40,-2,0],[-38,21,0],[-25,36,0],[0,42,0],[25,36,0],[38,21,0],[40,-2,0]];
      tube(head,'#463971',arc,3.85);
      tube(head,'#b4a0fc',arc.map(([x,y,z])=>[x,y,z+2.6]),1.9);
      for(const s of both) {
        toy('#393156',s*38,-2,0,6,14,13,-s*.1);
        toy('#8d6dec',s*41.5,-2,1,5.4,12,12,-s*.1);
        toy('#cda8ff',s*44,-2,3,3,8.5,8.8,-s*.1);
      }
      break;
    }
    case 5:
      toy('#ffae22',0,32,5,27,8.3,25,0,.56);
      for(let i=0;i<7;i++) {
        const a=i*2*Math.PI/7;
        const horizontal=Math.sin(a), depth=Math.cos(a);
        const x=horizontal*22, z=5+depth*21;
        toy('#ffd04b',x,38,z,6.1,9,6.4,-horizontal*.43,.62);
        toy('#ffe584',x*1.15,46.4,5+depth*24,2.4,2.5,2.4,0,.68);
      }
      toy('#ff4760',0,35,31.3,3.9,5,2.2,0,.93);
      break;
    case 6:
      toy('#8ad765',0,21,0,39.6,18.5,35);
      toy('#89db64',0,16,0,40,6,36.3);
      for(const s of both) {
        toy('#8ae36e',s*20,34,15,11.5,11.6,11);
        toy(ivory,s*20,34,22,8.6,8.4,5);
        toy(ink,s*19,34,26.3,4.1,5.2,2,0,.74);
        toy('#ffffff',s*19-1.3,36,28,1.45,1.45,1);
        toy('#ff967b',s*16,21,31.4,3.8,1.8,1.6).rotation.y=s*.44;
      }
      tube(head,'#203f39',[[-7,24,34.5],[0,21,35.8],[7,24,34.5]],1.1);
      break;
  }
  return {head, eyes};
};
