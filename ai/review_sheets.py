"""Compone le anteprime di ai_review (originale | AI) in fogli da 2 per la revisione a vista.
  python review_sheets.py <cartella_uscita> [prefisso...]
"""
import os, sys, glob, cv2, numpy as np
REV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ai_review")
out = sys.argv[1]; pre = [p.lower() for p in sys.argv[2:]]
os.makedirs(out, exist_ok=True)
files = sorted(f for f in glob.glob(os.path.join(REV, "*.jpg"))
               if not pre or any(os.path.basename(f).lower().startswith(p) for p in pre))
for i in range(0, len(files), 2):
    tiles = []
    for f in files[i:i+2]:
        im = cv2.imread(f)[:, :1920]
        cv2.putText(im, os.path.splitext(os.path.basename(f))[0], (12, 40), cv2.FONT_HERSHEY_SIMPLEX,
                    1.2, (0, 255, 255), 3)
        tiles.append(im)
    cv2.imwrite(os.path.join(out, "sheet_%02d.jpg" % (i // 2)), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(len(files), "anteprime,", (len(files) + 1) // 2, "fogli in", out)
