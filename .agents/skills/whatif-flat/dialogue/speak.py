import ctypes as c
import sys
import wave
import espeakng_loader as loader

lib = loader.load_library()
rate = lib.espeak_Initialize(2, 0, loader.get_data_path().encode(), 0)
chunks = []

@c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
def collect(buf, n, events):
    if buf and n:
        chunks.append(c.string_at(buf, n * 2))
    return 0

lib.espeak_SetSynthCallback(collect)
voice, line, dest = sys.argv[1:]
if rate <= 0 or lib.espeak_SetVoiceByName({'F':b'th+f3','M':b'th+m3'}[voice]):
    raise RuntimeError('Thai voice missing')
lib.espeak_SetParameter(1, 155, 0)
raw = line.encode()
if lib.espeak_Synth(raw, len(raw)+1, 0, 1, 0, 1, None, None) or not chunks:
    raise RuntimeError('Synthesis failed')
with wave.open(dest,'wb') as f:
    f.setparams((1,2,rate,0,'NONE','NONE'))
    f.writeframes(b''.join(chunks))
