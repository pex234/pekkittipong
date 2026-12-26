import {loadFonts,rr} from './engine.js';
import {pose,person} from './rig.js';
import {CAST,lines} from './cast.js';
import {checkShots} from './shots.js';
const c=document.querySelector('#c').getContext('2d'),clean=new URLSearchParams(location.search).has('clean');
const ink='#17243b', gold='#ffda65';
const rect=(x,y,w,h,color,r=0)=>{c.fillStyle=color; c.beginPath();c.roundRect(x,y,w,h,r);c.fill()};
const oval=(x,y,w,h,color,a=0)=>{c.fillStyle=color;c.beginPath();c.ellipse(x,y,w,h,a,0,7);c.fill()};
let boxes,heads,feet,poses,layers,panels;
function label(what,text,x,y,size,col,max){
  c.textAlign='center'; c.textBaseline='middle';
  do {c.font='700 '+size+'px Kanit'; if(c.measureText(text).width<max) break; size--}while(size>20);
  const w=c.measureText(text).width+size*.18;
  boxes.push({what,x0:x-w/2,x1:x+w/2,y0:y-size*.68,y1:y+size*.68,fill:col,outline:ink,lw:.16});
  if(!clean){c.lineJoin='round';c.lineWidth=size*.16;c.strokeStyle=ink;c.strokeText(text,x,y);c.fillStyle=col;c.fillText(text,x,y)}
}
function office(t,single){
  rect(0,0,1080,1920,'#f5dfb9');
  rect(60,315,960,820,'#fff4d8',35);
  const sky=c.createLinearGradient(0,360,0,1050);sky.addColorStop(0,'#63bacc');sky.addColorStop(1,'#f9e6ba');
  rect(85,340,910,750,sky,18);
  oval(774,525,110,110,'#ffe398');
  for(let j=0;j<4;j++){
    const x=130+j*207+t*11,y=445+100*(j%3);
    oval(x,y,59,12,'#fff6de');oval(x+7,y-9,31,21,'#fff6de');
  }
  for(let i=0;i<10;i++){
    const h=135+((i*173)%292),x=85+91*i;
    rect(x,1090-h,91,h,['#6498a3','#63909e','#85b2b4'][i%3]);
    for(let y=1110-h;y<1080;y+=47)for(let j=0;j<2;j++)rect(x+14+j*34,y,20,29,'#b3d3ca');
  }
  for(const x of [360,700])rect(x,338,18,760,'#fff4d8');
  rect(0,1105,1080,265,'#d79768');rect(0,1105,1080,22,'#9b604f');
  for(let x=15;x<1080;x+=51)rect(x,1127,6,222,'#c18461');
  rect(0,1340,1080,580,'#83b5ad');rect(0,1335,1080,25,'#2d6367');
  for(let i=-3;i<5;i++){c.save(); c.translate(540+140*i,1360); c.rotate(-i*.22);rect(0,0,5,920,'#719f9d');c.restore()}
  for(let y of [1430,1550,1770])rect(0,y,1080,5,'#719f9d');
  // Office clock and potted plant
  c.save();if(single)c.translate(-335,0);
  oval(539,450,89,89,ink);oval(539,450,78,78,'#fff6dc');
  for(let i=0;i<12;i++)oval(539+65*Math.cos(i*.524),450+65*Math.sin(i*.524),4,4,ink);
  for(let [a,h,col] of [[-1,40,ink],[.45,55,ink],[t*.8,60,'#d45041']]){
    c.save();c.translate(539,450);c.rotate(a);rect(-4,-h,8,h,col,4);c.restore()
  }
  oval(539,450,8,8,ink);c.restore();
  if(single)return;
  for(let i=-2;i<=2;i++)oval(540+i*27,1182+Math.abs(i)*29,25,96,i%2?'#04695c':'#348d70',i*.47);
  rect(486,1250,108,118,'#c95439',18);rect(473,1246,134,31,'#ff9561',7);
  layers.push({id:'plant',kind:'prop',d:4,order:0,x:540,gy:1368,pxm:360,wm:.38,hm:.82});
}
function render(time){
  let i=Math.min(lines.length-1,Math.floor(time/3)),u=time-3*i;
  const {who,text,gesture,emo,tag,lip,from,to,beat}=lines[i];
  boxes=[];heads=[];feet=[];poses=[];layers=[];panels=[];
  const single=[1,3,5,7,8].includes(beat);
  office(u,single);
  const subjects=single?[who]:['F','M'];
  for(const id of subjects){
    const speak=id===who,dir=id==='F'?1:-1;
    const scale=single?3.04:2.42;
    const x=single?540-dir*50:id==='F'?259:821, y=single?1500:1450;
    const kind=speak?gesture:(beat===9?'recoil':'idle');
    const P=pose(kind,u*3), head={}, f={who:id,shot:i,h:scale*345,d:3};
    const wave=Math.sin(u*3.8+dir), emphasis=Math.sin(Math.min(1,u/.65)*Math.PI);
    P.head+=wave*.055;P.lean+=.018*wave;
    P.ar[0]+=.10*wave+(speak?.38*emphasis:0);
    P.el[0]+=.09*Math.sin(u*5);
    poses.push({who:id,shot:i,kind,P});
    person(c,x,y,scale,{...CAST[id],dir,P,t:u,head,feet:f,emo:speak?emo:beat===9?'worry':'neutral',mouth:speak?(lip[Math.floor(u*30+1e-6)]||0):0});
    heads.push({who:id,x0:head.x-head.r,y0:head.y-head.r,x1:head.x+head.r,y1:head.y+head.r});
    feet.push({...f,hr:f.headRot});
    layers.push({kind:'actor',id,d:f.d,order:layers.length,x,gy:y,pxm:f.h/1.75});
  }
  rect(0,0,1080,283,ink);rect(0,280,1080,9,gold);
  label('series','WHAT IF   /   01     •     ฝ่ายบุคคล',540,82,43,gold,900);
  label('title',tag,540,189,86,'#ffffff',894);
  if(beat===6||beat===9){
    const k=Math.min(1,u*4);
    for(let j=0;j<42;j++){
      c.save();c.translate((j*113+u*67)%1080,300+((j*41+u*290)%800));c.rotate(j+u*5);rect(-8,-14,16,28*k,[gold,'#f95660','#fff7dc'][j%3]);c.restore()
    }
  }
  if(u>=from&&u<to){
    rect(56,1556,968,216,ink,40);
    label('actor',who==='F'?'คุณฝน  •  ฝ่ายบุคคล':'ต้น  •  ผู้สมัคร',540,1607,38,who==='F'?'#90f7d7':gold,820);
    label('sub',text,540,1700,70,'#ffffff',870);
  }
  rect(70,1830,940,12,'#427677',6);rect(70,1830,940*time/window.DUR,12,ink,6);
}
window.DUR=lines.length*3;
window.SHOTLIST=()=>lines.map((s,i)=>[s.tag,i*3,i*3+3]);
window.SHOTGAPS=()=>checkShots(window.SHOTLIST(),window.DUR);
window.SUBS=lines.map((s,i)=>({text:s.text,t0:i*3+s.from,t1:i*3+s.to,keys:[]}));
Object.assign(window,{render,HEADS:()=>heads,TEXTBOX:()=>boxes,TEXTSTYLES:()=>boxes,PANELS:()=>panels,
 FEET_AT:t=>{render(t);return feet},POSES_AT:t=>{render(t);return poses},
 LAYERS_AT:t=>{render(t);return {layers,cover:[]}}});
await loadFonts();render(0);window.READY=true;
