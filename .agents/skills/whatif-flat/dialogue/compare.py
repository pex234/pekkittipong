from voices import synth, SR
import sys
from pathlib import Path
import soundfile as sf
out=Path(sys.argv[1])
line='ถ้าโกหกไม่ได้หนึ่งวัน'
for name,x in zip(['original','lowered'],synth([('F',line),('M',line)],out/'voice')):
    sf.write(out/(name+'.wav'),x,SR)
