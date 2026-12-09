"""AI-redrawn backgrounds for Grim Fandango Remastered.

  python backgrounds.py export          -> copy the 2560x1920 GrimHD backgrounds to ai_todo/<year>/<area>/
  python backgrounds.py install         -> align the images in ai_done/ and install them into Mods/gfai
  python backgrounds.py install --force -> also reinstall images that are already installed
  python backgrounds.py install --force --installed-only
                                        -> redo only the backgrounds currently in Mods/gfai
                                           (e.g. after changing COLOR_LOCK / TONE_MATCH)
  python backgrounds.py remove <name>   -> remove one background from the mod (GrimHD's is used again)

Images in ai_done must have the same name as the background (any of png, jpg, webp).
Subfolders are allowed.
"""
import os, sys, shutil, json, datetime
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlays

HOME = os.environ.get("GFP_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # GrimFandango_pimped folder
GAME = os.environ.get("GF_GAME") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(GAME, "Mods", "grimhd", "assets")
MOD = os.path.join(GAME, "Mods", "gfai")
TODO = os.path.join(HOME, "ai_todo")
DONE = os.path.join(HOME, "ai_done")
REVIEW = os.path.join(HOME, "ai_review")
REPORT = os.path.join(HOME, "ai_report.txt")
W, H = 2560, 1920
CHAPTERS = {"DATA000": "common", "DATA001": "year1", "DATA002": "year2", "DATA003": "year3", "DATA004": "year4"}
EXTS = (".png", ".jpg", ".jpeg", ".webp")

# acceptance thresholds (measured at 640x480, i.e. in original game pixels)
MIN_CC = 0.55        # edge correlation after alignment
MAX_SHIFT = 6.0      # largest shift corrected, px
MAX_SCALE = 0.04     # largest deformation corrected (4%)
MAX_RESIDUAL = 2.0   # largest local error left after correction, px

# colour lock: pulls the base hues (not light or detail) back to those of the original
# background. 0 = off, 1 = full. COLOR_SIGMA = radius in pixels (at 2560x1920).
COLOR_LOCK = 0.85
COLOR_SIGMA = 40
# tone match: image models tend to lift the shadows. Per image, the dark and middle tones
# follow GrimHD's (keeping the original mood), the brightest 15% stays as the AI drew it
# (lamps, windows, new light). Applied as a luminance scale in linear RGB, so colours keep
# their saturation. 0 = off, 1 = full.
TONE_MATCH = 0.8
TONE_PCT = [0, 5, 15, 30, 50, 70, 85, 95, 100]       # percentiles of lightness
TONE_W = [1, 1, 1, 1, 0.8, 0.5, 0, 0, 0]               # how much each follows GrimHD


def color_lock(orig, out, strength=COLOR_LOCK, sigma=COLOR_SIGMA):
    if strength <= 0:
        return out
    a = cv2.cvtColor(orig, cv2.COLOR_BGR2LAB).astype(np.float32)
    b = cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
    # work at 1/4 size for speed: the correction is low-frequency anyway
    small = lambda x: cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    blur = lambda x: cv2.GaussianBlur(x, (0, 0), sigma / 4)
    d = blur(small(a[..., 1:])) - blur(small(b[..., 1:]))
    d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC)
    b[..., 1:] += d * strength
    return cv2.cvtColor(np.clip(b, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def _to_lin(x):
    x = x.astype(np.float32) / 255
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def _to_srgb(x):
    x = np.clip(x, 0, 1)
    return (np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


_LUMA = np.array([0.0722, 0.7152, 0.2126], np.float32)   # BGR


def tone_match(orig, out, amount=TONE_MATCH):
    if amount <= 0:
        return out
    small = cv2.resize(orig, (640, 480), interpolation=cv2.INTER_AREA)
    l_orig = np.cbrt(_to_lin(small) @ _LUMA)
    lin = _to_lin(out)
    Y = lin @ _LUMA
    L = np.cbrt(Y)                                        # ~perceptual lightness
    src = np.percentile(L[::4, ::4], TONE_PCT)
    dst = np.percentile(l_orig, TONE_PCT)
    tgt = np.maximum.accumulate(src + (dst - src) * np.array(TONE_W) * amount)
    L2 = np.interp(L, src, tgt).astype(np.float32)
    return _to_srgb(lin * ((L2 ** 3 + 1e-6) / (Y + 1e-6))[..., None])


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
        zone = stem.split("_")[0] if "_" in stem else "other"
        out = os.path.join(TODO, CHAPTERS[d], zone)
        os.makedirs(out, exist_ok=True)
        dst = os.path.join(out, f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(SRC, d, f), dst)
            n += 1
    print(f"{len(idx)} backgrounds indexed, {n} copied to {TODO}")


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
        return None, {"cc": 0.0, "reason": "alignment failed"}
    shift = float(np.hypot(M[0, 2], M[1, 2]))
    scale = float(np.abs(M[:, :2] - np.eye(2)).max())
    # remaining local error on a 4x4 grid
    al = cv2.warpAffine(eb, M, (640, 480), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    res = []
    for y in range(0, 480, 120):
        for x in range(0, 640, 160):
            (dx, dy), r = cv2.phaseCorrelate(ea[y:y+120, x:x+160].copy(), al[y:y+120, x:x+160].copy())
            if r > 0.3:  # only areas with enough detail
                res.append(np.hypot(dx, dy))
    resid = float(np.median(res)) if res else 0.0
    worst = float(max(res)) if res else 0.0
    Mf = M.copy(); Mf[:, 2] *= W / 640
    out = cv2.warpAffine(enh, Mf, (W, H), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REFLECT)
    info = {"cc": float(cc), "shift": shift, "scale": scale, "resid": resid, "worst": worst}
    why = []
    if cc < MIN_CC: why.append(f"edges do not match (cc {cc:.2f})")
    if shift > MAX_SHIFT: why.append(f"shifted by {shift:.1f} px")
    if scale > MAX_SCALE: why.append(f"deformed by {scale*100:.1f}%")
    if resid > MAX_RESIDUAL: why.append(f"residual error {resid:.1f} px")
    info["reason"] = "; ".join(why)
    out = tone_match(orig, color_lock(orig, out))
    return out, info


def side_by_side(orig, out, path):
    a = cv2.resize(orig, (960, 720), interpolation=cv2.INTER_AREA)
    b = cv2.resize(out, (960, 720), interpolation=cv2.INTER_AREA)
    ea = cv2.Canny(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), 60, 150)
    eb = cv2.Canny(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), 60, 150)
    ov = np.zeros_like(a); ov[..., 2] = ea; ov[..., 1] = eb  # red=original, green=AI, yellow=match
    cv2.imwrite(path, np.hstack([a, b, ov]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def install(force=False, installed_only=False):
    idx = index()
    os.makedirs(DONE, exist_ok=True)
    os.makedirs(REVIEW, exist_ok=True)
    if not os.path.exists(os.path.join(MOD, "info.json")):
        os.makedirs(MOD, exist_ok=True)
        json.dump({"name": "GFAI", "version": "0.1.0", "author": "GrimFandango_pimped", "contact": "", "homepage": "",
                   "description": "AI-redrawn backgrounds aligned to GrimHD",
                   "grimmod_version": ">=1.0"}, open(os.path.join(MOD, "info.json"), "w"), indent=2)
    lines, ok, ko, skip, unk = [], 0, 0, 0, []
    for root, dirs, files in os.walk(DONE):
        dirs[:] = [x for x in dirs if not x.startswith("_")]   # _old = archive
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
            if installed_only and not os.path.exists(dst):
                continue
            if not force and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                skip += 1; continue
            orig = cv2.imread(os.path.join(SRC, d, name))
            enh = cv2.imread(src)
            if enh is None:
                lines.append(f"ERROR    {f}: cannot read"); ko += 1; continue
            ar = enh.shape[1] / enh.shape[0]
            out, info = align(orig, enh)
            prev = os.path.join(REVIEW, key + ".jpg")
            if out is not None:
                side_by_side(orig, out, prev)
            if abs(ar - 4 / 3) > 0.03:
                info["reason"] = (info["reason"] + "; " if info["reason"] else "") + f"aspect {ar:.2f} instead of 4:3"
            stat = f"cc {info['cc']:.2f}  shift {info.get('shift',0):.1f}px  deform {info.get('scale',0)*100:.1f}%  residual {info.get('resid',0):.1f}px (max {info.get('worst',0):.1f})"
            if info["reason"]:
                lines.append(f"REJECTED {key}: {info['reason']}  [{stat}]"); ko += 1
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                cv2.imwrite(dst, out, [cv2.IMWRITE_PNG_COMPRESSION, 3])
                lines.append(f"OK       {key}  [{stat}]"); ok += 1
                overlays.process(d, name, log=lines.append)
    for u in unk:
        lines.append(f"UNKNOWN  {u}: no background with this name")
    head = (f"{datetime.datetime.now():%Y-%m-%d %H:%M}  installed {ok}, rejected {ko}, "
            f"already installed {skip}, unknown names {len(unk)}")
    report = head + "\n" + "\n".join(lines) + "\n"
    with open(REPORT, "a", encoding="utf-8") as fh:
        fh.write(report + "\n")
    print(report)
    print(f"Previews (original | AI | edges: yellow = match) in {REVIEW}")


def remove(name):
    key = os.path.splitext(name)[0].lower()
    idx = index()
    if key not in idx:
        print("unknown name"); return
    d, f = idx[key]
    p = os.path.join(MOD, "assets", d, f)
    if os.path.exists(p):
        os.remove(p); print("removed", p)
        # also mention overlays regenerated for this background (GrimHD ones come back if deleted)
        zone = key.split("_")[0] + "_"
        for f in os.listdir(os.path.join(MOD, "assets", d)):
            k = os.path.splitext(f)[0].lower()
            if k.startswith(zone) and k not in idx:
                bm = overlays.bm_index().get(k)
                if bm and bm[2:4] != [640, 480]:
                    print("  (overlay", f, "is still there: run 'python overlays.py' to rebuild it, or delete it by hand)")
    else:
        print("not installed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "export": export()
    elif cmd == "install": install("--force" in sys.argv, "--installed-only" in sys.argv)
    elif cmd == "remove" and len(sys.argv) > 2: remove(sys.argv[2])
    else: print(__doc__)
