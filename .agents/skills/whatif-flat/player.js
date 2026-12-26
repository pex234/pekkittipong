// Appended to the original demo's scene definitions in a temporary project.
import {font} from './engine.js';
const scenes = {street:[s1,0], spread:[s2,T.s2], escape:[s3,T.s3], mountains:[s5,T.s5]};
function person(c,x,y,k,opts) {
  drawActor(c,x,y,k,opts.zombie ? opts : {...opts,...current.actor});
}
let current;
window.DUR = timeline.at(-1).end;
window.SHOTLIST = () => timeline.map(s => [s.name,s.start,s.end]);
window.SHOTGAPS = () => checkShots(window.SHOTLIST(),window.DUR);
window.SUBS = timeline.map(s => ({t0:s.start,t1:s.end,text:s.th,keys:[]}));
window.EV = [];
window.render = t => {
  resetTexts();
  current = timeline.find(s => t < s.end) || timeline.at(-1);
  const {scene,start,end,th,en} = current;
  const [paint,offset] = scenes[scene];
  ctx.save();
  paint(ctx,offset+t-start);
  ctx.restore();
  subtitle(ctx,t,start,end,[[th]],en);
};
window.TEXTS = t => { window.render(t); return texts().slice(); };
await loadFonts();
for (const s of timeline) {
  for (const [label,weight,size] of [[s.th,700,66],[s.en,400,32]]) {
    ctx.font = font(weight,size);
    if (ctx.measureText(label).width > W-140) throw Error('Caption too wide: '+label);
  }
}
window.render(0);
window.READY = true;
