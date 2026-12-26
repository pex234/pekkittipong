import {spawn} from 'node:child_process';
import {once} from 'node:events';
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const {openDemo,closeServer}=await import(pathToFileURL(process.env.LEMO_OPUSCAR_HOME+'/core/render/page.mjs'));
const {browser,page}=await openDemo(process.argv[2],{w:1080,h:1920});
try{
 for(const {i,path} of JSON.parse(fs.readFileSync(0,'utf8'))){
  const tmp=path+'.'+process.pid+'.mp4';
  const ff=spawn('ffmpeg',['-v','error','-f','image2pipe','-framerate','30','-vcodec','mjpeg','-i','-','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','16',tmp],{stdio:['pipe','inherit','inherit']});
  const done=once(ff,'close');
  for(let f=0;f<90;f++){
   const jpg=await page.evaluate(t=>{window.render(t);return document.querySelector('#c').toDataURL('image/jpeg',.96).split(',')[1]},3*i+f/30);
   if(!ff.stdin.write(Buffer.from(jpg,'base64')))await once(ff.stdin,'drain');
  }
  ff.stdin.end();
  if((await done)[0]!==0) throw Error('encoding failed');
  fs.renameSync(tmp,path);
  console.log('Rendered',i+1);
 }
}finally{await browser.close();closeServer()}
