"""Restauro classico delle voci italiane di Manny: EQ di adattamento verso il doppiaggio
inglese + leggera espansione della dinamica. Genera una demo in samples/."""
import sys, os, re, json
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from analyze_lib import load, save, idx  # noqa: E402

RATE = 24000
NFFT = 2048


def avg_spectrum(names):
    acc = []
    win = np.hanning(NFFT)
    for nm in names:
        x, rate, _ = load(nm)
        x = x.astype(np.float64) / 32768
        fr = [x[i:i + NFFT] * win for i in range(0, len(x) - NFFT, NFFT // 2)]
        if not fr:
            continue
        rms = np.array([np.sqrt(np.mean(f ** 2)) for f in fr])
        keep = [f for f, r in zip(fr, rms) if r > rms.max() * 0.1]
        P = np.mean([np.abs(np.fft.rfft(f)) ** 2 for f in keep], axis=0)
        acc.append(P / np.mean(P[(np.fft.rfftfreq(NFFT, 1 / rate) > 300) & (np.fft.rfftfreq(NFFT, 1 / rate) < 3000)]))
    return np.mean(acc, axis=0)


def correction_curve(n_lines=160, max_db=8.0):
    cache = os.path.join(HERE, 'eq_curve.json')
    if os.path.exists(cache):
        c = json.load(open(cache))
        return np.array(c['f']), np.array(c['g'])
    manny = sorted(k[3:] for k in idx if re.match(r'it_..ma\d', k) and ('en_' + k[3:]) in idx)
    pick = manny[::max(1, len(manny) // n_lines)][:n_lines]
    Pit = avg_spectrum(['it_' + b for b in pick])
    Pen = avg_spectrum(['en_' + b for b in pick])
    f = np.fft.rfftfreq(NFFT, 1 / RATE)
    g = 10 * np.log10(Pen + 1e-20) - 10 * np.log10(Pit + 1e-20)
    # lisciatura a 1/3 di ottava
    gs = np.empty_like(g)
    for i, fc in enumerate(f):
        lo, hi = fc / 2 ** (1 / 6), fc * 2 ** (1 / 6)
        m = (f >= max(lo, 1)) & (f <= hi)
        gs[i] = g[m].mean() if m.any() else g[i]
    gs[f < 80] = 0.0                    # non toccare i bassissimi
    gs[f > 11500] = gs[(f > 10500) & (f <= 11500)].mean()
    gs = np.clip(gs, -max_db, max_db)
    json.dump({'f': f.tolist(), 'g': gs.tolist(), 'lines': len(pick)}, open(cache, 'w'))
    return f, gs


def make_fir(f, g_db, ntaps=511):
    return signal.firwin2(ntaps, f / (RATE / 2), 10 ** (g_db / 20), fs=2.0)


def expand(x, amount=0.35, max_db=6.0):
    """Espansione: alza i picchi e abbassa le parti deboli attorno al livello medio del parlato."""
    env = np.abs(signal.hilbert(x))
    a = np.exp(-1 / (0.005 * RATE)); r = np.exp(-1 / (0.080 * RATE))
    e = np.empty_like(env); s = 0.0
    for i, v in enumerate(env):          # inviluppo con attacco/rilascio
        s = a * s + (1 - a) * v if v > s else r * s + (1 - r) * v
        e[i] = s
    lev = 20 * np.log10(e + 1e-6)
    speech = lev[lev > lev.max() - 30]
    ref = np.median(speech) if len(speech) else lev.max()
    gain = np.clip((lev - ref) * amount, -max_db, max_db)
    gain[lev < lev.max() - 45] = 0.0      # silenzio: non pompare il rumore
    return x * 10 ** (gain / 20)


def process(x, fir, exp_amount):
    y = x.astype(np.float64) / 32768
    y = np.convolve(y, fir, mode='same')   # FIR a fase lineare, nessun ritardo
    if exp_amount > 0:
        y = expand(y, exp_amount)
    peak = np.max(np.abs(y))
    y *= 10 ** (-0.5 / 20) / max(peak, 1e-9)   # picco a -0.5 dBFS come l'originale
    return np.clip(np.round(y * 32767), -32768, 32767).astype(np.int16)


def crest(x):
    x = x.astype(np.float64) / 32768
    return 20 * np.log10(np.max(np.abs(x)) / (np.sqrt(np.mean(x ** 2)) + 1e-9))


if __name__ == '__main__':
    f, g = correction_curve()
    print('curva di correzione (dB):')
    for a in [100, 250, 500, 1000, 2000, 3000, 4000, 6000, 8000, 10000, 11000]:
        print(f'  {a:>6} Hz: {np.interp(a, f, g):+5.1f}')
    fir = make_fir(f, g)
    demo = ['acma002', 'arma129', 'bima072', 'bima170']
    for b in demo:
        x, rate, _ = load(f'it_{b}.wav')
        eq = process(x, fir, 0)
        full = process(x, fir, 0.35)
        save(f'it_{b}_A_eq.wav', eq, rate)
        save(f'it_{b}_B_eq_dinamica.wav', full, rate)
        en, _, _ = load(f'en_{b}.wav')
        print(f'{b}: cresta originale {crest(x):.1f} dB, EQ {crest(eq):.1f}, EQ+dinamica {crest(full):.1f}, inglese {crest(en):.1f}')
