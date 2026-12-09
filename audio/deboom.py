"""Riduzione del rimbombo: solo un filtro low-shelf sotto ~250 Hz, nient'altro.
Il volume viene pareggiato con l'originale (stessa energia, non stesso picco)."""
import sys, os
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_lib import load, save

RATE = 24000

def low_shelf(gain_db, fc, q=0.707):
    # biquad low-shelf (RBJ cookbook)
    A = 10 ** (gain_db / 40); w = 2 * np.pi * fc / RATE
    alpha = np.sin(w) / (2 * q); c = np.cos(w); sA = 2 * np.sqrt(A) * alpha
    b = [A * ((A + 1) - (A - 1) * c + sA), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sA)]
    a = [(A + 1) + (A - 1) * c + sA, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sA]
    return np.array(b) / a[0], np.array(a) / a[0]

def process(x, gain_db, fc=250):
    y = x.astype(np.float64) / 32768
    b, a = low_shelf(gain_db, fc)
    z = signal.lfilter(b, a, y)
    # pareggio volume: stessa energia RMS dell'originale, senza superare il picco originale
    z *= np.sqrt(np.mean(y ** 2)) / (np.sqrt(np.mean(z ** 2)) + 1e-12)
    pk = np.max(np.abs(z)); lim = max(np.max(np.abs(y)), 0.5)
    if pk > lim:
        z *= lim / pk
    return np.clip(np.round(z * 32767), -32768, 32767).astype(np.int16)

for b in ['acma002', 'arma129', 'bima072', 'bima170']:
    x, rate, _ = load(f'it_{b}.wav')
    save(f'it_{b}_C1_bassi-3dB.wav', process(x, -3), rate)
    save(f'it_{b}_C2_bassi-5dB.wav', process(x, -5), rate)
print('ok')
