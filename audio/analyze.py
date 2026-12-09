import sys, os, struct, re, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lab import entries
from mcmp import decode_mcmp, riff_info

G = os.environ.get("GF_GAME") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'samples')
os.makedirs(OUT, exist_ok=True)
idx = {}
for lab in ['VOX0000.LAB', 'VOX0001.LAB', 'VOX0002.LAB', 'VOX0003.LAB', 'VOX0004.LAB']:
    for nm, off, sz in entries(os.path.join(G, lab)):
        idx[nm.lower()] = (lab, off, sz)

def load(name):
    lab, off, sz = idx[name]
    with open(os.path.join(G, lab), 'rb') as f:
        f.seek(off); d = f.read(sz)
    h, s, ch = decode_mcmp(d)
    c, rate, bits = riff_info(h)
    return np.array(s, dtype=np.int16), rate, c

def save(name, x, rate):
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(x.tobytes())

def spectrum(x, rate):
    x = x.astype(np.float64) / 32768
    n = 2048
    win = np.hanning(n)
    frames = [x[i:i + n] * win for i in range(0, len(x) - n, n // 2)]
    rms = np.array([np.sqrt(np.mean(f ** 2)) for f in frames])
    keep = [f for f, r in zip(frames, rms) if r > rms.max() * 0.1]  # solo parti parlate
    P = np.mean([np.abs(np.fft.rfft(f)) ** 2 for f in keep], axis=0)
    return np.fft.rfftfreq(n, 1 / rate), 10 * np.log10(P + 1e-20)

# battute di Manny presenti sia in italiano che in inglese
manny = sorted(k[3:] for k in idx if k.startswith('it_') and re.match(r'it_..ma\d', k) and ('en_' + k[3:]) in idx)
pick = manny[::max(1, len(manny) // 40)][:40]
print('battute di Manny con entrambe le lingue:', len(manny), 'analizzate:', len(pick))
bands = [(0, 1000), (1000, 3000), (3000, 5000), (5000, 7000), (7000, 9000), (9000, 11000), (11000, 12000)]
acc = {'it': [], 'en': []}
stats = {'it': [], 'en': []}
for i, base in enumerate(pick):
    for lang in ('it', 'en'):
        x, rate, ch = load(lang + '_' + base)
        if i < 4:
            save(f'{lang}_{base[:-4]}.wav', x, rate)
        f, P = spectrum(x, rate)
        acc[lang].append(np.interp(np.arange(0, 12001, 50), f, P))
        xf = x.astype(np.float64) / 32768
        peak = np.max(np.abs(xf)); rms = np.sqrt(np.mean(xf ** 2))
        clip = np.mean(np.abs(x) >= 32700)
        stats[lang].append((rate, ch, 20 * np.log10(peak + 1e-9), 20 * np.log10(peak / (rms + 1e-9)), clip))
fr = np.arange(0, 12001, 50)
for lang in ('it', 'en'):
    P = np.mean(acc[lang], axis=0)
    P -= P[(fr > 300) & (fr < 3000)].max()
    st = np.array(stats[lang])
    print(f'\n== {lang.upper()}  rate={sorted(set(st[:,0]))}  ch={sorted(set(st[:,1]))}')
    print(f'   picco medio {st[:,2].mean():.1f} dBFS, fattore di cresta medio {st[:,3].mean():.1f} dB, campioni al limite {st[:,4].mean()*100:.3f}%')
    print('   energia per banda (dB rispetto al picco 0.3-3 kHz):')
    for a, b in bands:
        m = (fr >= a) & (fr < b)
        print(f'     {a/1000:4.1f}-{b/1000:4.1f} kHz: {P[m].mean():6.1f}')
    # frequenza oltre la quale lo spettro resta sotto -50 dB
    above = fr[P > -50]
    print(f'   banda utile (sopra -50 dB) fino a ~{above.max()/1000:.1f} kHz')
print('\ncampioni salvati in', OUT)
