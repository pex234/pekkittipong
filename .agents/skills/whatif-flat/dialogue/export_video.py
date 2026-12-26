from voices import HERE,digest
import subprocess,json,os
from pathlib import Path

def export(page,lines,cast):
    out=page.parent
    cache=out.parent/'cache'
    cache.mkdir(exist_ok=True)
    shared=digest(*[f.read_bytes() for f in sorted(page.rglob('*')) if f.is_file() and f.name!='cast.js'],
                  cast,(HERE/'encode.mjs').read_bytes(),len(lines),
                  (Path(os.environ['LEMO_OPUSCAR_HOME'])/'core/lib.js').read_bytes(),
                  subprocess.check_output([os.environ['PLAYWRIGHT_CHROME'],'--version']),
                  subprocess.check_output(['ffmpeg','-version']))
    jobs=[]
    listing=[]
    for i,item in enumerate(lines):
        clip=cache/(digest(shared,i,item)+'.mp4')
        listing.append("file '"+clip.name+"'")
        if not clip.is_file(): jobs.append(dict(i=i,path=str(clip)))
    print('Shot cache hits',len(lines)-len(jobs),flush=True)
    if jobs:
        subprocess.run(['node',HERE/'encode.mjs',page],input=json.dumps(jobs).encode(),check=True)
    manifest=cache/(digest(out)+'.txt')
    manifest.write_text('\n'.join(listing)+'\n')
    tmp=out/'check.mp4'
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-i',manifest,'-i',out/'mix.wav','-c:v','copy','-c:a','aac','-b:a','128k','-movflags','+faststart',tmp],check=True)
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',tmp]))
    v,a=meta['streams']
    if (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']),a['codec_name'])!=(1080,1920,'30/1',len(lines)*90,'aac') or abs(float(a['duration'])-len(lines)*3)>.04:
        raise ValueError(meta)
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',tmp,'-f','null','-'],check=True)
    tmp.replace(out/(out.name+'.mp4'))
