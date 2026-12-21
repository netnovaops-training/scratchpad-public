"""12-18: cut wide transparent garden sheets (garden_sheet.py) into separate plant groups for a sprite set.
Splits at empty column gaps (alpha coverage ~0 for >=12 px), trims each piece to its alpha box, drops pieces under
8% of sheet width. Scores bushiness = leaf cover in the bottom 40% of the piece (bare tree-form stems score low);
Jason 12-18: "Bushes are fine" -> keep score >= .6 (.35 let tree-form stalks through) in rows/keep/, rest in rows/drop/. Writes contact sheets.
python cut_rows.py <dir with garden-*.png>"""
import sys, glob, os, json, numpy as np
from PIL import Image
d = sys.argv[1]; res = []
for sub in ("keep", "drop"): os.makedirs(f"{d}/rows/{sub}", exist_ok=True)
for f in sorted(glob.glob(f"{d}/garden-*.png")):
    im = Image.open(f).convert("RGBA"); a = np.asarray(im)[..., 3] > 24; W = im.width
    filled = a.sum(0) > 2; runs, x = [], 0
    while x < W:
        if filled[x]:
            s = x
            while x < W and filled[x:x + 12].any(): x += 1
            runs.append((s, x))
        x += 1
    for i, (s, e) in enumerate(runs):
        if e - s < .08 * W: continue
        pc = im.crop((s, 0, e, im.height)); bb = pc.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
        pc = pc.crop(bb); al = np.asarray(pc)[..., 3] > 24; h = al.shape[0]
        bush = float(al[int(h * .6):].mean()); kind = "keep" if bush >= .6 else "drop"
        n = f"{d}/rows/{kind}/{os.path.basename(f)[:-4]}-p{i + 1}.webp"; pc.save(n, quality=88, method=6)
        res.append({"file": n, "bush": round(bush, 2), "w": pc.width, "h": pc.height, "kind": kind})
json.dump(res, open(f"{d}/rows/pieces.json", "w"), indent=1)
for kind in ("keep", "drop"):
    ps = [r for r in res if r["kind"] == kind]
    if not ps: continue
    sheet = Image.new("RGB", (1500, 190 * ((len(ps) + 2) // 3)), (90, 110, 80))
    for k, r in enumerate(ps):
        pc = Image.open(r["file"]); pc.thumbnail((490, 170)); sheet.paste(pc, ((k % 3) * 500 + 5, (k // 3) * 190 + 5), pc)
    sheet.save(f"{d}/rows/{kind}.jpg", quality=86)
print(sum(r["kind"] == "keep" for r in res), "keep /", len(res), "pieces")
