"""Armonizza ritagli (.png) e animazioni (.mkv) di GrimHD con i fondali AI installati.

Ogni ritaglio è un pezzo di fondale (porta aperta, cassetto, maschera del tubo...) che il
gioco disegna sopra il fondale. Se il fondale è stato rielaborato, il ritaglio di GrimHD
resta nello stile vecchio e si vede come una macchia rettangolare. Qui lo ricostruisco:
dove il ritaglio è uguale al fondale GrimHD prendo i pixel del fondale AI; dove differisce
(la parte che cambia davvero) tengo il ritaglio, corretto nei colori verso il fondale AI.
"""
import os, sys, glob, json, struct, shutil, subprocess, tempfile
import numpy as np
import cv2

GAME = os.environ.get("GF_GAME") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(GAME, "Mods", "grimhd", "assets")
MOD = os.path.join(GAME, "Mods", "gfai", "assets")
BMIDX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bm_index.json")
S = 4  # GrimHD = 4x
# ritagli assegnati a mano quando il confronto automatico e' incerto
FORCE = {"mo_door_open_comp": "mo_0_ddtws"}


def sure(scores, best):
    """True se il ritaglio appartiene chiaramente a 'best'. Gli oggetti in primo piano
    (es. il tubo dei messaggi) non somigliano a nessun fondale: armonizzarli col fondale
    sbagliato incolla pezzi di un'altra inquadratura e li rende 'semitrasparenti'."""
    rest = sorted((v for k, v in scores.items() if k != best), reverse=True)
    second = rest[0] if rest else 0.0
    return not rest or scores[best] >= 0.6 or scores[best] >= 1.4 * second


def bm_index():
    if os.path.exists(BMIDX):
        return json.load(open(BMIDX))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audio"))
    import lab
    idx = {}
    for L in sorted(glob.glob(os.path.join(GAME, "*.LAB"))):
        try:
            ents = lab.entries(L)
        except Exception:
            continue
        with open(L, "rb") as f:
            for n, off, size in ents:
                if not n.lower().endswith(".bm") or size < 140:
                    continue
                f.seek(off); h = f.read(140)
                if h[:4] != b"BM  ":
                    continue
                num, x, y = struct.unpack_from("<3I", h, 16)
                w, hh = struct.unpack_from("<2I", h, 128)
                idx[n[:-3].lower()] = [x, y, w, hh, num]
    json.dump(idx, open(BMIDX, "w"))
    return idx


def ffmpeg_frames(path, outdir):
    cmd = ["ffmpeg", "-v", "error", "-y", "-c:v", "libvpx-vp9", "-i", path,
           "-pix_fmt", "rgba", os.path.join(outdir, "f%03d.png")]
    if subprocess.run(cmd).returncode != 0:   # libvpx a volte crasha a caso: riprova
        subprocess.run(cmd, check=True)
    return sorted(glob.glob(os.path.join(outdir, "f*.png")))


def ffmpeg_encode(frames_dir, fps, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps),
                    "-i", os.path.join(frames_dir, "g%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "12",
                    "-auto-alt-ref", "0", "-row-mt", "1", out], check=True)


def harmonize(o_rgb, bc, ac):
    """o_rgb: ritaglio GrimHD; bc/ac: stessa zona del fondale GrimHD e del fondale AI."""
    o = o_rgb.astype(np.float32); b = bc.astype(np.float32); a = ac.astype(np.float32)
    d = np.abs(cv2.GaussianBlur(o, (0, 0), 1.5) - cv2.GaussianBlur(b, (0, 0), 1.5)).max(2)
    m = np.clip((d - 12) / 18, 0, 1)
    m = cv2.dilate(m, np.ones((9, 9), np.uint8))
    m = cv2.GaussianBlur(m, (0, 0), 4)[..., None]
    gain = (cv2.GaussianBlur(a, (0, 0), 24) + 4) / (cv2.GaussianBlur(b, (0, 0), 24) + 4)
    gain = np.clip(gain, 0.5, 2.0)
    out = a * (1 - m) + np.clip(o * gain, 0, 255) * m
    return out.astype(np.uint8), float(m.mean())


def match_score(o_rgb, alpha, bc):
    w = (alpha > 0.5) if alpha is not None else np.ones(o_rgb.shape[:2], bool)
    same = np.abs(o_rgb.astype(int) - bc.astype(int)).max(2) < 14
    return float((same & w).sum() / max(w.sum(), 1))


def process(data, bg_name, log=print):
    """Rigenera i ritagli di GrimHD collegati al fondale AI data/bg_name."""
    idx = bm_index()
    stem = os.path.splitext(bg_name)[0].lower()
    zone = stem.split("_")[0] + "_"
    gh_bg = cv2.imread(os.path.join(SRC, data, bg_name))
    ai_bg = cv2.imread(os.path.join(MOD, data, bg_name))
    # altri fondali della stessa zona (per assegnare ogni ritaglio al suo fondale)
    others = {}
    for f in os.listdir(os.path.join(SRC, data)):
        k = os.path.splitext(f)[0].lower()
        if f.lower().endswith(".png") and k.startswith(zone) and k in idx and idx[k][2:4] == [640, 480]:
            others[k] = f
    done = []
    for f in sorted(os.listdir(os.path.join(SRC, data))):
        k, ext = os.path.splitext(f)
        k = k.lower(); ext = ext.lower()
        if not k.startswith(zone) or k in others or ext not in (".png", ".mkv"):
            continue
        # le animazioni hanno nomi diversi dai .bm in qualche caso: prova il nome pieno
        if k not in idx:
            continue
        x, y, w, h, num = idx[k]
        X, Y, W, H = x * S, y * S, w * S, h * S
        if X + W > gh_bg.shape[1] or Y + H > gh_bg.shape[0]:
            continue
        # primo fotogramma / immagine per decidere a quale fondale appartiene
        tmp = tempfile.mkdtemp(prefix="gfai_")
        try:
            if ext == ".png":
                im = cv2.imread(os.path.join(SRC, data, f), cv2.IMREAD_UNCHANGED)
                frames = [im]
            else:
                paths = ffmpeg_frames(os.path.join(SRC, data, f), tmp)
                frames = [cv2.imread(p, cv2.IMREAD_UNCHANGED) for p in paths]
            if frames[0].shape[1] != W or frames[0].shape[0] != H:
                frames = [cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4) for fr in frames]
            def split(fr):
                return (fr[..., :3], fr[..., 3] / 255.0) if fr.shape[2] == 4 else (fr, None)
            rgb0, al0 = split(frames[0])
            scores = {}
            for ok, of in others.items():
                obg = gh_bg if ok == stem else cv2.imread(os.path.join(SRC, data, of))
                scores[ok] = match_score(rgb0, al0, obg[Y:Y+H, X:X+W])
            best = FORCE.get(k) or max(scores, key=scores.get)
            if best != stem:
                continue
            dst = os.path.join(MOD, data, f)
            if k not in FORCE and not sure(scores, best):
                if os.path.exists(dst):
                    os.remove(dst)
                log(f"   overlay {f}: unsure which background ({', '.join(f'{a} {b*100:.0f}%' for a, b in sorted(scores.items(), key=lambda t: -t[1])[:2])}): keeping GrimHD")
                continue
            bc, ac = gh_bg[Y:Y+H, X:X+W], ai_bg[Y:Y+H, X:X+W]
            outs, changed = [], []
            for fr in frames:
                rgb, al = split(fr)
                new, ch = harmonize(rgb, bc, ac)
                changed.append(ch)
                if al is not None:
                    new = np.dstack([new, fr[..., 3]])
                outs.append(new)
            if ext == ".png":
                cv2.imwrite(dst, outs[0])
            else:
                fps = 12
                try:
                    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                        "stream=r_frame_rate", "-of", "csv=p=0", os.path.join(SRC, data, f)],
                                       capture_output=True, text=True).stdout.strip()
                    nnum, den = r.split("/"); fps = round(int(nnum) / int(den), 3)
                except Exception:
                    pass
                for i, o in enumerate(outs, 1):
                    fr = o if o.shape[2] == 4 else np.dstack([o, np.full(o.shape[:2], 255, np.uint8)])
                    cv2.imwrite(os.path.join(tmp, "g%03d.png" % i), fr)
                ffmpeg_encode(tmp, fps, dst)
            done.append(f)
            log(f"   overlay {f}: rebuilt ({len(outs)} frames, changed part {np.mean(changed)*100:.0f}%, "
                f"similarity {scores[stem]*100:.0f}%)")
        except Exception as e:
            log(f"   overlay {f}: ERROR {e}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return done


if __name__ == "__main__":
    # rigenera i ritagli per tutti i fondali AI installati
    for data in sorted(os.listdir(MOD)) if os.path.isdir(MOD) else []:
        for f in sorted(os.listdir(os.path.join(MOD, data))):
            k = os.path.splitext(f)[0].lower()
            if f.lower().endswith(".png") and bm_index().get(k, [0, 0, 0, 0])[2:4] == [640, 480]:
                print(data, f)
                process(data, f)
