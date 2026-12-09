"""Rielabora i fondali di GrimFandango_pimped/ai_todo con Gemini e li installa nella mod gfai.

Uso (la chiave va nella variabile d'ambiente GEMINI_API_KEY):
  python gemini_batch.py [filtro...] [opzioni]

  filtro       parti del percorso da elaborare, es.: do   anno1   anno2/ce   do_1_winws
               (senza filtro: tutti i fondali)
  --prova      non chiama l'API: mostra cosa farebbe e quanto costerebbe
  --size 2K    risoluzione chiesta al modello: 1K, 2K (predefinita) o 4K
  --limit N    elabora al massimo N fondali
  --redo       rifà anche quelli già presenti in ai_done
  --jobs N     richieste in parallelo (predefinito 2)
  --model ID   modello (predefinito: gemini-3-pro-image-preview)
  --no-install non lancia l'allineamento/installazione alla fine

Il prompt è in GrimFandango_pimped/ai/prompt.txt.
"""
import os, sys, json, time, base64, glob, io, subprocess, shutil
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
GFW = os.path.dirname(HERE)
TODO = os.path.join(GFW, "ai_todo")
DONE = os.path.join(GFW, "ai_done")
LOG = os.path.join(GFW, "ai_gemini_log.txt")
MODEL = "gemini-3-pro-image-preview"
PRICE = {"1K": 0.134, "2K": 0.134, "4K": 0.24}   # $ a immagine, indicativo
INPUT_LONG_SIDE = 2048                          # lato lungo dell'immagine inviata


def args():
    a = sys.argv[1:]
    o = {"filters": [], "prova": False, "size": "2K", "limit": 0, "redo": False,
         "jobs": 2, "model": MODEL, "install": True}
    i = 0
    while i < len(a):
        x = a[i]
        if x == "--prova": o["prova"] = True
        elif x == "--redo": o["redo"] = True
        elif x == "--no-install": o["install"] = False
        elif x in ("--size", "--limit", "--jobs", "--model"):
            v = a[i + 1]; i += 1
            k = x[2:]
            o[k] = v.upper() if k == "size" else (int(v) if k in ("limit", "jobs") else v)
        elif x in ("-h", "--help"): print(__doc__); sys.exit(0)
        else: o["filters"].append(x.lower().replace("\\", "/"))
        i += 1
    if o["size"] not in PRICE: sys.exit("--size deve essere 1K, 2K o 4K")
    return o


def excluded():
    p = os.path.join(HERE, "escludi.txt")
    if not os.path.exists(p):
        return set()
    return {l.split("#")[0].strip().lower() for l in open(p, encoding="utf-8") if l.split("#")[0].strip()}


def todo_list(o):
    skip = excluded()
    done = {os.path.splitext(f)[0].lower() for f in os.listdir(DONE)} if os.path.isdir(DONE) else set()
    out = []
    for p in sorted(glob.glob(os.path.join(TODO, "**", "*.png"), recursive=True)):
        rel = os.path.relpath(p, TODO).replace("\\", "/").lower()
        stem = os.path.splitext(os.path.basename(p))[0].lower()
        if stem in skip:
            continue
        segs = rel.split("/")
        if o["filters"] and not any(rel.startswith(f) or f in segs or stem.startswith(f)
                                    for f in o["filters"]):
            continue
        if stem in done and not o["redo"]:
            continue
        out.append(p)
    return out[:o["limit"]] if o["limit"] else out


def encode(path):
    img = cv2.imread(path)
    h, w = img.shape[:2]
    s = INPUT_LONG_SIDE / max(h, w)
    if s < 1:
        img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return base64.b64encode(buf.tobytes()).decode()


def call(key, model, prompt, b64, size):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt},
                                {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
        "generationConfig": {"responseModalities": ["IMAGE"],
                             "imageConfig": {"aspectRatio": "4:3", "imageSize": size}},
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    for c in res.get("candidates", []):
        for part in c.get("content", {}).get("parts", []):
            d = part.get("inlineData") or part.get("inline_data")
            if d and d.get("data"):
                return base64.b64decode(d["data"]), d.get("mimeType", d.get("mime_type", "image/png"))
    reason = res.get("promptFeedback") or [c.get("finishReason") for c in res.get("candidates", [])]
    raise RuntimeError(f"nessuna immagine nella risposta ({reason})")


def work(path, key, o, prompt):
    stem = os.path.splitext(os.path.basename(path))[0]
    b64 = encode(path)
    wait = 20
    for attempt in range(5):
        try:
            data, mime = call(key, o["model"], prompt, b64, o["size"])
            ext = ".jpg" if "jpeg" in mime else ".webp" if "webp" in mime else ".png"
            arch = os.path.join(DONE, "_vecchie")
            for old in glob.glob(os.path.join(DONE, stem + ".*")):
                os.makedirs(arch, exist_ok=True)
                b, e = os.path.splitext(os.path.basename(old))
                ts = time.strftime("%Y%m%d_%H%M%S", time.localtime(os.path.getmtime(old)))
                shutil.move(old, os.path.join(arch, f"{b}_{ts}{e}"))
            with open(os.path.join(DONE, stem + ext), "wb") as f:
                f.write(data)
            return stem, None
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            try:
                msg = json.loads(raw)["error"]["message"]
            except Exception:
                msg = raw[:500]
            msg = " ".join(msg.split())
            if e.code == 402 or (e.code == 429 and "quota" in msg.lower()):
                return stem, f"QUOTA: {msg}"     # piano/fatturazione: inutile ritentare
            if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(wait); wait *= 2; continue
            return stem, f"HTTP {e.code}: {msg}"
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 4:
                time.sleep(wait); wait *= 2; continue
            return stem, f"rete: {e}"
        except Exception as e:
            return stem, str(e)
    return stem, "troppi tentativi"


def main():
    o = args()
    items = todo_list(o)
    cost = len(items) * PRICE[o["size"]]
    print(f"{len(items)} fondali da elaborare, risoluzione {o['size']}, modello {o['model']}")
    print(f"costo stimato: circa {cost:.2f} $ (indicativo, verifica i prezzi Google)")
    if o["prova"] or not items:
        for p in items[:30]:
            print("  ", os.path.relpath(p, TODO))
        if len(items) > 30: print(f"   ... e altri {len(items) - 30}")
        return
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("Manca la variabile d'ambiente GEMINI_API_KEY")
    prompt = open(os.path.join(HERE, "prompt.txt"), encoding="utf-8").read().strip()
    os.makedirs(DONE, exist_ok=True)
    ok = 0
    with ThreadPoolExecutor(max(1, o["jobs"])) as ex, open(LOG, "a", encoding="utf-8") as log:
        futs = [ex.submit(work, p, key, o, prompt) for p in items]
        for n, f in enumerate(as_completed(futs), 1):
            stem, err = f.result()
            line = f"[{n}/{len(items)}] {stem}: " + ("ok" if not err else "ERRORE " + err)
            print(line, flush=True)
            log.write(time.strftime("%Y-%m-%d %H:%M ") + line + "\n")
            ok += not err
            if err and err.startswith("QUOTA"):
                for other in futs:
                    other.cancel()
                print("Quota esaurita o fatturazione non attiva: mi fermo.")
                break
    print(f"completati {ok} su {len(items)}")
    if o["install"] and ok:
        subprocess.run([sys.executable, os.path.join(HERE, "gfai.py"), "install"])


if __name__ == "__main__":
    main()
