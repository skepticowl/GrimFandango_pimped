import sys, os, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mcmp import decode_mcmp, riff_info
from lab import entries

G = os.environ.get("GF_GAME") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(HERE, 'samples')
os.makedirs(OUT, exist_ok=True)
idx = {}
for _lab in ['VOX0000.LAB', 'VOX0001.LAB', 'VOX0002.LAB', 'VOX0003.LAB', 'VOX0004.LAB']:
    for _nm, _off, _sz in entries(os.path.join(G, _lab)):
        idx[_nm.lower()] = (_lab, _off, _sz)

def load(name):
    lab, off, sz = idx[name.lower()]
    with open(os.path.join(G, lab), 'rb') as f:
        f.seek(off); d = f.read(sz)
    h, s, ch = decode_mcmp(d)
    c, rate, bits = riff_info(h)
    return np.array(s, dtype=np.int16), rate, c

def save(name, x, rate):
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(x.tobytes())
