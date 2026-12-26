from pathlib import Path
import hashlib, json, os, subprocess, sys, time
import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
BASE=Path(os.getenv('MAKHAM_HOME','/workspace/scratch/MakHamTTS'))/'webdemo'
SR=24000

def digest(*parts):
    return hashlib.sha256(b'\0'.join(p if isinstance(p,bytes) else str(p).encode() for p in parts)).hexdigest()

def synth(lines,cache,engine='makham'):
    cache.mkdir(exist_ok=True,parents=True)
    if engine=='makham':
        import onnxruntime as ort
        model=BASE/'paradee_thai_int8.onnx'
        fingerprint=hashlib.sha256(model.read_bytes()).hexdigest()
        if fingerprint!='ad179a2c11b54b1185e84d9c0b759a57058588405620f12163084aaad250813d':
            raise RuntimeError('Unexpected ONNX file')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=1
        session=ort.InferenceSession(str(model),opts,providers=['CPUExecutionProvider'])
        print(session.get_providers(),flush=True)
        vocab=json.loads((BASE/'config.json').read_text())['vocab']
        phones=json.loads(subprocess.check_output(['node',HERE/'phones.mjs',BASE],input=json.dumps([r[1] for r in lines]).encode()))
    result=[]
    for i,(role,text,*_) in enumerate(lines):
        key=digest(engine,role,text,Path(__file__).read_bytes(),(fingerprint,phones[i],vocab) if engine=='makham' else '')
        path=cache/(key+'.wav')
        if not path.exists():
            if engine=='makham':
                phone=phones[i]
                missing=set(phone)-vocab.keys()
                if missing or not phone: raise ValueError((text,phone,missing))
                ids=[0]+[vocab[x] for x in phone]+[0]
                start=time.perf_counter()
                x=session.run(None,{'input_ids':np.array([ids],np.int64),'speed':np.array([1.0],np.float32)})[0].ravel()
                print(text,phone,round(len(x)/SR,2),round(time.perf_counter()-start,3),flush=True)
                if role=='M':
                    # Lower pitch and formants, restore speaking rate below.
                    x=filter_pcm(x,'asetrate=19800,aresample=24000,atempo=1.19')
            else:
                import tempfile
                with tempfile.TemporaryDirectory() as tmp:
                    if engine=='edge':
                        name={'F':'Premwadee','M':'Niwat'}[role]
                        dest=Path(tmp)/'edge.mp3'
                        subprocess.run([sys.executable,HERE/'edge_voice.py',f'th-TH-{name}Neural',text,dest],check=True)
                    elif engine=='espeak-test':
                        dest=Path(tmp)/'test.wav'
                        subprocess.run([sys.executable,HERE/'speak.py',role,text,dest],check=True)
                    else: raise ValueError(engine)
                    x=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',dest,'-f','f32le','-ac','1','-ar',str(SR),'-']),'<f4')
            if not np.isfinite(x).all() or np.max(abs(x))<.001: raise ValueError(text)
            active=np.flatnonzero(abs(x)>.006*np.max(abs(x)))
            x=x[max(0,active[0]-480):active[-1]+960]
            if len(x)>2.56*SR:
                x=filter_pcm(x,'atempo='+str(len(x)/(2.52*SR)))
            if len(x)>2.64*SR or len(x)<.25*SR: raise ValueError(text)
            sf.write(path,x*.78/np.max(abs(x)),SR)
        result.append(sf.read(path)[0])
    return result

def filter_pcm(x,filters):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-f','f32le','-ar',str(SR),'-i','-','-af',filters,'-f','f32le','-'],input=x.astype('<f4').tobytes()),'<f4')
