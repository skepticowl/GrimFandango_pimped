"""Builds VOXPATCH001.LAB: Manny's voice lines properly resampled to 48 kHz (bass -3 dB),
made from the VOX files of the installed game. No audio is distributed with the mod.

usage: python make_voices.py [language] [output_file]
  language     en (default), it, fr, es, de, pt  -> the voice language of your game
  output_file  default: <game folder>/VOXPATCH001.LAB

The game loads every .LAB in its folder by itself: to go back to the original voices,
delete VOXPATCH001.LAB.
"""
import os, re, sys, shutil, tempfile
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

LANGS = ("en", "it", "fr", "es", "de", "pt")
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
    lang = (sys.argv[1] if len(sys.argv) > 1 else "en").lower()
    if lang not in LANGS:
        sys.exit("unknown language: %s (valid: %s)" % (lang, ", ".join(LANGS)))
    import analyze_lib
    from lab import entries
    from build_voices import work
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(analyze_lib.G, "VOXPATCH001.LAB")

    # original (mixed-case) names of the voice files, as in the game's VOX*.LAB
    orig = {}
    for lab in ['VOX0000.LAB', 'VOX0001.LAB', 'VOX0002.LAB', 'VOX0003.LAB', 'VOX0004.LAB']:
        for nm, _, _ in entries(os.path.join(analyze_lib.G, lab)):
            orig[nm.lower()] = nm
    rx = re.compile(r"^%s_..ma\d" % lang)
    names = sorted(orig[k] for k in analyze_lib.idx if rx.search(k))
    if not names:
        sys.exit("no Manny lines found for language '%s'" % lang)
    print("%d Manny lines (%s) to process..." % (len(names), lang))

    tmp = tempfile.mkdtemp(prefix="gfp_voices_")
    try:
        with Pool(min(16, os.cpu_count() or 4)) as p:
            skipped = [r for r in p.imap_unordered(work, [(n, tmp, RATE, BASS_DB) for n in names], chunksize=8) if r[1]]
        # build_voices writes lowercase names: restore the original ones
        for f in os.listdir(tmp):
            os.rename(os.path.join(tmp, f), os.path.join(tmp, orig[f]))
        n, size = make_lab(tmp, dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("done: %d files, %.0f MB -> %s" % (n, size / 1e6, dst))
    if skipped:
        print("skipped (stereo, left original): %d" % len(skipped))


if __name__ == "__main__":
    main()
