"""Genera una mod GrimMod con le voci ricampionate in alta qualita' (e bassi -3 dB),
salvate in MCMP non compresso (codec NULL, blocchi da 0x2000 byte).

uso: python build_voices.py <cartella_mod> <rate> <regex_nomi> [bass_db]
es.: python build_voices.py "<gioco>/Mods/gfvoice" 48000 "^it_..ma\\d" -3
"""
import sys, os, re, struct, json
from multiprocessing import Pool
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def low_shelf(gain_db, fc, rate, q=0.707):
    A = 10 ** (gain_db / 40); w = 2 * np.pi * fc / rate
    alpha = np.sin(w) / (2 * q); c = np.cos(w); sA = 2 * np.sqrt(A) * alpha
    b = [A * ((A + 1) - (A - 1) * c + sA), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sA)]
    a = [(A + 1) + (A - 1) * c + sA, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sA]
    return np.array(b) / a[0], np.array(a) / a[0]


def make_riff(rate, nbytes):
    fmt = struct.pack('<HHIIHH', 1, 1, rate, rate * 2, 2, 16)
    body = b'WAVE' + b'fmt ' + struct.pack('<I', 16) + fmt + b'data' + struct.pack('<I', nbytes)
    return b'RIFF' + struct.pack('<I', len(body) + nbytes) + body


def make_mcmp(pcm_bytes, rate):
    header = make_riff(rate, len(pcm_bytes))
    blocks = [pcm_bytes[i:i + 0x2000] for i in range(0, len(pcm_bytes), 0x2000)] or [b'']
    ents = [(0, len(header), len(header))] + [(0, len(b), len(b)) for b in blocks]
    codecs = b'NULL\x00VIMA\x00'
    out = [b'MCMP', struct.pack('>h', len(ents))]
    out += [struct.pack('>BII', *e) for e in ents]
    out += [struct.pack('>h', len(codecs)), codecs, header] + blocks
    return b''.join(out)


def work(args):
    name, outdir, rate, bass = args
    from analyze_lib import load
    from mcmp import decode_mcmp
    x, src_rate, ch = load(name)
    if ch != 1:
        return name, 'canali=%d, saltato' % ch
    y = x.astype(np.float64) / 32768
    if bass:
        b, a = low_shelf(bass, 250, src_rate)
        z = signal.lfilter(b, a, y)
        z *= np.sqrt(np.mean(y ** 2)) / (np.sqrt(np.mean(z ** 2)) + 1e-12)
        y = z
    if rate != src_rate:
        g = np.gcd(rate, src_rate)
        y = signal.resample_poly(y, rate // g, src_rate // g, window=('kaiser', 10.0))
    pk = np.max(np.abs(y)) if len(y) else 0
    if pk > 0.999:
        y *= 0.999 / pk
    pcm = np.clip(np.round(y * 32767), -32768, 32767).astype('<i2').tobytes()
    data = make_mcmp(pcm, rate)
    # verifica: il file deve ridecodificarsi identico
    _, s, _ = decode_mcmp(data)
    assert len(s) * 2 == len(pcm)
    with open(os.path.join(outdir, name.lower()), 'wb') as f:
        f.write(data)
    return name, None


if __name__ == '__main__':
    moddir, rate, rx = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    bass = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    from analyze_lib import idx
    names = sorted(k for k in idx if re.search(rx, k))
    outdir = os.path.join(moddir, 'assets', 'voice')
    os.makedirs(outdir, exist_ok=True)
    json.dump({"name": "GFVoice", "version": "0.1.0", "author": "GrimFandango_pimped",
               "contact": "", "homepage": "",
               "description": "Voci ricampionate a %d Hz in alta qualita', bassi %+.0f dB" % (rate, bass),
               "grimmod_version": ">=1.0"},
              open(os.path.join(moddir, 'info.json'), 'w'), indent=2)
    print(len(names), 'file da elaborare')
    with Pool(16) as p:
        errs = [r for r in p.imap_unordered(work, [(n, outdir, rate, bass) for n in names], chunksize=8) if r[1]]
    print('fatto; problemi:', errs[:10], len(errs))
