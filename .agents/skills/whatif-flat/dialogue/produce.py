from voices import HERE, SR, synth, digest
from export_video import export
import json, os, shutil, sys, subprocess, re
from pathlib import Path
import numpy as np
import soundfile as sf

KIT=HERE.parent
LIB=Path(os.environ.setdefault('LEMO_OPUSCAR_HOME','/workspace/lemo-opuscar'))
os.environ.setdefault('PLAYWRIGHT_CHROME','/usr/bin/chromium')
CHECKS='shot sub face motion foot layer layout head contrast'.split()

def mix(lines,waves,out):
    length=len(lines)*3
    speech=np.zeros(SR*length)
    stamps=[]
    def stamp(t):
        m=round(t*1000)
        return f'{m//3600000:02d}:{m//60000%60:02d}:{m//1000%60:02d},{m%1000:03d}'
    for i,(s,x) in enumerate(zip(lines,waves)):
        a=i*3*SR+7200
        speech[a:a+len(x)]=x
        start=a/SR
        end=(a+len(x))/SR
        s.update({'from':.30,'to':end-i*3})
        rms=np.sqrt(np.mean(speech[i*3*SR:(i+1)*3*SR].reshape(90,-1)**2,axis=1))
        s['lip']=np.round(np.clip((rms-.004)/max(.02,np.percentile(rms,94)),0,1)**.66,3).tolist()
        stamps.append(f"{i+1}\n{stamp(start)} --> {stamp(end)}\n{s['text']}\n\n")
    (out/'thai.srt').write_text(''.join(stamps))
    bed=np.zeros_like(speech)
    fx=np.zeros_like(bed)
    def tone(track,start,hz,d,amp,sweep=0):
        part=track[round(start*SR):round((start+d)*SR)]
        t=np.arange(len(part))/SR
        phase=2*np.pi*(hz*t+sweep*t*t)
        part+=amp*(np.sin(phase)+.22*np.sin(phase*2.01))*np.minimum(t*140,1)*np.exp(-5*t/d)
    # Original plucked motif, bass and UI pops. Leave a beat of silence before the joke.
    for j in range(length*2):
        if 48<=j<54: continue
        note=[60,67,64,69,57,65,62,71,59,66,62,69][j%12]
        tone(bed,j*.5,440*2**((note-69)/12),.32,.028)
        if j%2==0: tone(bed,j*.5, [98,110,130.81][j//6%3],.46,.035)
    for i in range(len(lines)):
        tone(fx,i*3+.06,430,.20,.11,1100)
    for t,h in [(18.1,760),(18.24,1140),(24.14,380),(28.95,540),(29.15,360),(29.42,185)]:
        tone(fx,t,h,.38,.12,-155 if t>24 else 0)
    total=speech+fx+bed
    total*=.90/max(.9,np.max(abs(total)))
    for name,track in [('dialogue',speech),('score',bed),('effects',fx),('mix',total)]:
        sf.write(out/(name+'.wav'),track,SR)
    (out/'timeline.json').write_text(json.dumps(lines,ensure_ascii=False,indent=2))

def build(spec,episode,out,engine):
    out.mkdir(parents=True,exist_ok=True)
    page=out/'page'
    page.mkdir(exist_ok=True)
    src=KIT/'demo/detail'
    for a,b in [('rig_cast3.js','rig.js'),('engine.js','engine.js'),('../shots.js','shots.js')]:
        shutil.copy(src/a,page/b)
    shutil.copytree(src/'fonts',page/'fonts',dirs_exist_ok=True)
    shutil.copy(HERE/'film.js',page)
    (page/'index.html').write_text((src/'index.html').read_text().replace('sheet.js','film.js'))
    data=spec['episodes'][episode]
    if engine == 'edge-preview':
        from stable_edge import preview
        waves = preview(data, out.parent / 'voice', out.parent / 'attempts.jsonl')
    elif engine == 'edge':
        from stable_edge import speech
        waves = speech(data, out.parent / 'voice')
    else:
        waves = synth(data, out.parent / 'voice', engine)
    lines=[dict(who=w,text=t,gesture=g,emo=e,tag=b,beat=i) for i,(w,t,g,e,b) in enumerate(data)]
    mix(lines,waves,out)
    (page/'cast.js').write_text('export const CAST='+json.dumps(spec['cast'])+', lines='+json.dumps(lines)+';')
    for role in ['F','M']:
        pair=next(((s,x) for s,x in zip(lines,waves) if s['who']==role),None)
        if pair: sf.write(out/(role+'.wav'),pair[1],SR)
    failures=[]
    with open(out/'checks.log','w') as log:
        for check in CHECKS:
            r=subprocess.run(['node',KIT/f'checks/{check}check.mjs',page,'--size','1080x1920'],capture_output=True,text=True)
            print(check,r.returncode,r.stdout[-250:],r.stderr[-300:] if r.returncode else '',flush=True)
            print(check,r.returncode,r.stdout,r.stderr,file=log,flush=True)
            if r.returncode: failures.append(check)
    if failures: raise RuntimeError(failures)
    return page,lines

if __name__=='__main__':
    path,out,engine,*names=sys.argv[1:]
    spec=json.loads(Path(path).read_text())
    if names==['--batch-approved']:
        names=list(spec['episodes'])
    elif len(names)!=1:
        raise SystemExit('Specify one episode or --batch-approved after approval')
    for name in names:
        if not re.fullmatch('[\\w-]+',name): raise ValueError(name)
        folder=Path(out).resolve()/name
        page,lines=build(spec,name,folder,engine)
        export(page,lines,spec['cast'])
