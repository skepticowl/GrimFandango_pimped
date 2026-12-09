"""Fondali AI per Grim Fandango Remastered.

  python gfai.py export    -> copia i fondali GrimHD 2560x1920 in GrimFandango_pimped/ai_todo/<capitolo>/<zona>/
  python gfai.py install   -> allinea le immagini in GrimFandango_pimped/ai_done/ e le installa in Mods/gfai
  python gfai.py install --force   -> reinstalla anche quelle già installate
  python gfai.py remove <nome>     -> toglie un fondale dalla mod (torna quello di GrimHD)

Le immagini in ai_done devono avere lo stesso nome del fondale (estensione libera:
png, jpg, webp). Le sottocartelle sono ammesse.
"""
import os, sys, shutil, json, datetime
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlays

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # cartella di GrimFandango_pimped
GAME = os.environ.get("GF_GAME") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(GAME, "Mods", "grimhd", "assets")
MOD = os.path.join(GAME, "Mods", "gfai")
TODO = os.path.join(HOME, "ai_todo")
DONE = os.path.join(HOME, "ai_done")
REVIEW = os.path.join(HOME, "ai_review")
REPORT = os.path.join(HOME, "ai_report.txt")
W, H = 2560, 1920
CHAPTERS = {"DATA001": "anno1", "DATA002": "anno2", "DATA003": "anno3", "DATA004": "anno4"}
EXTS = (".png", ".jpg", ".jpeg", ".webp")

# soglie di accettazione (misurate a 640x480, cioè in pixel del gioco originale)
MIN_CC = 0.55        # correlazione dei contorni dopo l'allineamento
MAX_SHIFT = 6.0      # spostamento massimo corretto, px
MAX_SCALE = 0.04     # deformazione massima corretta (4%)
MAX_RESIDUAL = 2.0   # scarto locale massimo dopo la correzione, px

# blocco dei colori: riporta le tinte di fondo (non luce né dettagli) a quelle del fondale
# originale. 0 = spento, 1 = pieno. COLOR_SIGMA = ampiezza in pixel (a 2560x1920).
COLOR_LOCK = 0.85
COLOR_SIGMA = 40


def color_lock(orig, out, strength=COLOR_LOCK, sigma=COLOR_SIGMA):
    if strength <= 0:
        return out
    a = cv2.cvtColor(orig, cv2.COLOR_BGR2LAB).astype(np.float32)
    b = cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
    # lavora a 1/4 per velocità: le correzioni sono comunque a bassa frequenza
    small = lambda x: cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    blur = lambda x: cv2.GaussianBlur(x, (0, 0), sigma / 4)
    d = blur(small(a[..., 1:])) - blur(small(b[..., 1:]))
    d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC)
    b[..., 1:] += d * strength
    return cv2.cvtColor(np.clip(b, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def index():
    idx = {}
    for d in sorted(os.listdir(SRC)):
        if d not in CHAPTERS:
            continue
        for f in os.listdir(os.path.join(SRC, d)):
            if not f.lower().endswith(".png"):
                continue
            p = os.path.join(SRC, d, f)
            h = cv2.imread(p, cv2.IMREAD_UNCHANGED)
            if h is not None and h.shape[1] == W and h.shape[0] == H:
                idx[os.path.splitext(f)[0].lower()] = (d, f)
    return idx


def export():
    idx = index()
    n = 0
    for stem, (d, f) in sorted(idx.items()):
        zone = stem.split("_")[0] if "_" in stem else "altro"
        out = os.path.join(TODO, CHAPTERS[d], zone)
        os.makedirs(out, exist_ok=True)
        dst = os.path.join(out, f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(SRC, d, f), dst)
            n += 1
    print(f"{len(idx)} fondali indicizzati, {n} copiati in {TODO}")


def edges(img):
    g = cv2.cvtColor(cv2.resize(img, (640, 480), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = g.astype(np.float32) / 255
    return cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 2), cv2.CV_32F)


def align(orig, enh):
    enh = cv2.resize(enh, (W, H), interpolation=cv2.INTER_LANCZOS4)
    ea, eb = edges(orig), edges(enh)
    M = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    try:
        cc, M = cv2.findTransformECC(ea, eb, M, cv2.MOTION_AFFINE, crit, None, 5)
    except cv2.error:
        return None, {"cc": 0.0, "motivo": "allineamento non riuscito"}
    shift = float(np.hypot(M[0, 2], M[1, 2]))
    scale = float(np.abs(M[:, :2] - np.eye(2)).max())
    # scarto locale residuo su una griglia 4x4
    al = cv2.warpAffine(eb, M, (640, 480), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    res = []
    for y in range(0, 480, 120):
        for x in range(0, 640, 160):
            (dx, dy), r = cv2.phaseCorrelate(ea[y:y+120, x:x+160].copy(), al[y:y+120, x:x+160].copy())
            if r > 0.3:  # solo zone con abbastanza dettaglio
                res.append(np.hypot(dx, dy))
    resid = float(np.median(res)) if res else 0.0
    worst = float(max(res)) if res else 0.0
    Mf = M.copy(); Mf[:, 2] *= W / 640
    out = cv2.warpAffine(enh, Mf, (W, H), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT)
    info = {"cc": float(cc), "shift": shift, "scale": scale, "resid": resid, "worst": worst}
    why = []
    if cc < MIN_CC: why.append(f"contorni poco simili (cc {cc:.2f})")
    if shift > MAX_SHIFT: why.append(f"spostata di {shift:.1f} px")
    if scale > MAX_SCALE: why.append(f"deformata del {scale*100:.1f}%")
    if resid > MAX_RESIDUAL: why.append(f"scarto residuo {resid:.1f} px")
    info["motivo"] = "; ".join(why)
    out = color_lock(orig, out)
    return out, info


def side_by_side(orig, out, path):
    a = cv2.resize(orig, (960, 720), interpolation=cv2.INTER_AREA)
    b = cv2.resize(out, (960, 720), interpolation=cv2.INTER_AREA)
    ea = cv2.Canny(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), 60, 150)
    eb = cv2.Canny(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), 60, 150)
    ov = np.zeros_like(a); ov[..., 2] = ea; ov[..., 1] = eb  # rosso=originale, verde=AI, giallo=coincidono
    cv2.imwrite(path, np.hstack([a, b, ov]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def install(force=False):
    idx = index()
    os.makedirs(DONE, exist_ok=True)
    os.makedirs(REVIEW, exist_ok=True)
    if not os.path.exists(os.path.join(MOD, "info.json")):
        os.makedirs(MOD, exist_ok=True)
        json.dump({"name": "GFAI", "version": "0.1.0", "author": "GrimFandango_pimped", "contact": "", "homepage": "",
                   "description": "Fondali rielaborati con AI, allineati a GrimHD",
                   "grimmod_version": ">=1.0"}, open(os.path.join(MOD, "info.json"), "w"), indent=2)
    lines, ok, ko, skip, unk = [], 0, 0, 0, []
    for root, dirs, files in os.walk(DONE):
        dirs[:] = [x for x in dirs if not x.startswith("_")]   # _vecchie = archivio
        for f in sorted(files):
            stem, ext = os.path.splitext(f)
            if ext.lower() not in EXTS:
                continue
            key = stem.lower()
            for suf in ("_enhanced", "_ai", "_flow"):
                if key.endswith(suf) and key[:-len(suf)] in idx:
                    key = key[:-len(suf)]
            if key not in idx:
                unk.append(f); continue
            d, name = idx[key]
            src = os.path.join(root, f)
            dst = os.path.join(MOD, "assets", d, name)
            if not force and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                skip += 1; continue
            orig = cv2.imread(os.path.join(SRC, d, name))
            enh = cv2.imread(src)
            if enh is None:
                lines.append(f"ERRORE  {f}: impossibile leggere"); ko += 1; continue
            ar = enh.shape[1] / enh.shape[0]
            out, info = align(orig, enh)
            prev = os.path.join(REVIEW, key + ".jpg")
            if out is not None:
                side_by_side(orig, out, prev)
            if abs(ar - 4 / 3) > 0.03:
                info["motivo"] = (info["motivo"] + "; " if info["motivo"] else "") + f"formato {ar:.2f} invece di 4:3"
            stat = f"cc {info['cc']:.2f}  spost {info.get('shift',0):.1f}px  deform {info.get('scale',0)*100:.1f}%  residuo {info.get('resid',0):.1f}px (max {info.get('worst',0):.1f})"
            if info["motivo"]:
                lines.append(f"SCARTATA {key}: {info['motivo']}  [{stat}]"); ko += 1
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                cv2.imwrite(dst, out, [cv2.IMWRITE_PNG_COMPRESSION, 3])
                lines.append(f"OK       {key}  [{stat}]"); ok += 1
                overlays.process(d, name, log=lines.append)
    for u in unk:
        lines.append(f"IGNOTA   {u}: nessun fondale con questo nome")
    head = (f"{datetime.datetime.now():%Y-%m-%d %H:%M}  installate {ok}, scartate {ko}, "
            f"già installate {skip}, nomi sconosciuti {len(unk)}")
    report = head + "\n" + "\n".join(lines) + "\n"
    with open(REPORT, "a", encoding="utf-8") as fh:
        fh.write(report + "\n")
    print(report)
    print(f"Anteprime (originale | AI | contorni: giallo=coincidono) in {REVIEW}")


def remove(name):
    key = os.path.splitext(name)[0].lower()
    idx = index()
    if key not in idx:
        print("nome sconosciuto"); return
    d, f = idx[key]
    p = os.path.join(MOD, "assets", d, f)
    if os.path.exists(p):
        os.remove(p); print("rimosso", p)
        # toglie anche i ritagli rigenerati per questo fondale (tornano quelli di GrimHD)
        zone = key.split("_")[0] + "_"
        for f in os.listdir(os.path.join(MOD, "assets", d)):
            k = os.path.splitext(f)[0].lower()
            if k.startswith(zone) and k not in idx:
                bm = overlays.bm_index().get(k)
                if bm and bm[2:4] != [640, 480]:
                    print("  (il ritaglio", f, "resta: rilancia 'python overlays.py' per rigenerarlo o cancellalo a mano)")
    else:
        print("non installato")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "export": export()
    elif cmd == "install": install("--force" in sys.argv)
    elif cmd == "remove" and len(sys.argv) > 2: remove(sys.argv[2])
    else: print(__doc__)
