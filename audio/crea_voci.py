"""Crea VOXPATCH001.LAB: le battute di Manny ricampionate bene a 48 kHz (bassi -3 dB),
partendo dai file VOX del gioco installato. Nessun file audio viene distribuito con la mod.

uso: python crea_voci.py [lingua] [file_uscita]
  lingua       it (predefinita), en, fr, es, de, pt  -> la lingua delle voci del tuo gioco
  file_uscita  predefinito: <cartella gioco>/VOXPATCH001.LAB

Il gioco carica da solo i .LAB nella sua cartella: per tornare alle voci originali basta
cancellare VOXPATCH001.LAB.
"""
import os, re, sys, shutil, tempfile
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

LANGS = ("it", "en", "fr", "es", "de", "pt")
RATE, BASS_DB = 48000, -3.0


def make_lab(src, dst):
    import struct
    names = sorted(os.listdir(src))
    strtab = b''.join(n.encode('latin1') + b'\0' for n in names)
    hdr = 16 + 16 * len(names) + len(strtab)
    ents, off, so = [], hdr, 0
    for n in names:
        sz = os.path.getsize(os.path.join(src, n))
        ents.append(struct.pack('<IIII', so, off, sz, 0))
        so += len(n) + 1; off += sz
    tmp = dst + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(b'LABN' + struct.pack('<III', 0x10000, len(names), len(strtab)))
        f.write(b''.join(ents)); f.write(strtab)
        for n in names:
            with open(os.path.join(src, n), 'rb') as g:
                f.write(g.read())
    os.replace(tmp, dst)
    return len(names), off


def main():
    lang = (sys.argv[1] if len(sys.argv) > 1 else "it").lower()
    if lang not in LANGS:
        sys.exit("lingua sconosciuta: %s (valide: %s)" % (lang, ", ".join(LANGS)))
    import analyze_lib
    from lab import entries
    from build_voices import work
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(analyze_lib.G, "VOXPATCH001.LAB")

    # nomi originali (con maiuscole) dei file voce, come nei VOX*.LAB del gioco
    orig = {}
    for lab in ['VOX0000.LAB', 'VOX0001.LAB', 'VOX0002.LAB', 'VOX0003.LAB', 'VOX0004.LAB']:
        for nm, _, _ in entries(os.path.join(analyze_lib.G, lab)):
            orig[nm.lower()] = nm
    rx = re.compile(r"^%s_..ma\d" % lang)
    names = sorted(orig[k] for k in analyze_lib.idx if rx.search(k))
    if not names:
        sys.exit("nessuna battuta di Manny trovata per la lingua '%s'" % lang)
    print("%d battute di Manny (%s) da elaborare..." % (len(names), lang))

    tmp = tempfile.mkdtemp(prefix="gfp_voci_")
    try:
        with Pool(min(16, os.cpu_count() or 4)) as p:
            skipped = [r for r in p.imap_unordered(work, [(n, tmp, RATE, BASS_DB) for n in names], chunksize=8) if r[1]]
        # build_voices scrive i nomi in minuscolo: ripristina quelli originali
        for f in os.listdir(tmp):
            os.rename(os.path.join(tmp, f), os.path.join(tmp, orig[f]))
        n, size = make_lab(tmp, dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("fatto: %d file, %.0f MB -> %s" % (n, size / 1e6, dst))
    if skipped:
        print("saltati (stereo, restano originali): %d" % len(skipped))


if __name__ == "__main__":
    main()
