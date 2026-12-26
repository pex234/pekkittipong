"""Acoustic diagnostics for isolated dialogue; no subjective MOS claim."""
import json,sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import correlate,find_peaks
root=Path(sys.argv[1])
lines=json.loads((root/'timeline.json').read_text())
x,sr=sf.read(root/'dialogue.wav')
results=[]
for i,line in enumerate(lines):
    a=x[round((3*i+line['from'])*sr):round((3*i+line['to'])*sr)]
    pitches=[]
    for j in range(0,len(a)-960,240):
        f=a[j:j+960]
        if np.std(f)<.023: continue
        r=correlate(f-f.mean(),f-f.mean())[959:]
        peaks=find_peaks(r[65:300])[0]+65
        if len(peaks):
            p=peaks[np.argmax(r[peaks])]
            if r[p]>.35*r[0]: pitches.append(sr/p)
    if not pitches or max(abs(a))>=1 or not any(line['lip']): raise ValueError(i)
    results.append({'line':i+1,'speaker':line['who'],'seconds':round(len(a)/sr,3),
        'pitch_hz_p10_p50_p90':np.percentile(pitches,[10,50,90]).round().astype(int).tolist(),
        'rms_dbfs':round(float(20*np.log10(np.std(a))),1),'open_frames':sum(q>.2 for q in line['lip'])})
print(json.dumps(results,indent=2))
