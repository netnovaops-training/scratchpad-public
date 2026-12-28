"""Find faces in the Google Photos People screenshots (CPU only), save crops + a numbered contact sheet."""
import glob, json, os
import numpy as np
from PIL import Image, ImageDraw
from insightface.app import FaceAnalysis
app = FaceAnalysis(name="buffalo_l", root="/models/insightface", providers=["CPUExecutionProvider"],
                   allowed_modules=["detection", "recognition"])
app.prepare(ctx_id=-1, det_size=(640, 640))
out, crops = [], []
for p in sorted(glob.glob("/tmp/seeds/in/*.png")):
    im = Image.open(p).convert("RGB"); W, H = im.size
    for f in app.get(np.ascontiguousarray(np.asarray(im)[:, :, ::-1])):
        x1, y1, x2, y2 = [float(v) for v in f.bbox]
        if f.det_score < 0.6 or y1 < 250 or y2 > 1890:      # skip header / nav bar / cut-off circles
            continue
        n = len(out)
        out.append({"n": n, "file": os.path.basename(p), "box": [x1, y1, x2, y2], "det": float(f.det_score),
                    "emb": f.normed_embedding.astype(float).tolist()})
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        # include the label under the circle so the name is visible on the sheet
        crops.append(im.crop((max(0, cx - 150), max(0, cy - 150), min(W, cx + 150), min(H, cy + 260))).resize((150, 205)))
json.dump(out, open("/tmp/seeds/faces.json", "w"))
cols = 10; rows = (len(crops) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 150, rows * 225), "white"); d = ImageDraw.Draw(sheet)
for i, c in enumerate(crops):
    x, y = (i % cols) * 150, (i // cols) * 225
    sheet.paste(c, (x, y + 20)); d.text((x + 4, y + 3), str(i), fill="red")
sheet.save("/tmp/seeds/sheet.jpg", quality=85)
print(len(out), "faces")
