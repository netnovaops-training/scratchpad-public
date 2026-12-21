"""Ground line finder (Jason 12-17: "retry connecting where the items are by following a flat line horizontal to
ensure the x axis can be determined"). For each straight-lens plate: the row where the open foreground ground starts
(the treeline/far edge meets the lawn) = the strongest LONG horizontal edge in the lower 35-85% of the picture,
scored per row as the share of columns with a strong vertical brightness change (a line must run across, not be one
object). Below it the ground is smooth; spots for add-ons go there, scaled by distance from the horizon.
Out: JSON {name: {"g": ground row 0..1, "conf": 0..1}} + a check sheet with the line drawn. Usage: IN_DIR OUT_JSON SHEET"""
import json, sys, pathlib
import numpy as np
from PIL import Image, ImageDraw
src, out, sheet = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
res, thumbs = {}, []
for f in sorted(src.glob("*.webp")):
    im = Image.open(f).convert("L"); W, H = im.size
    a = np.asarray(im.resize((400, int(400 * H / W))), dtype=np.float32); h = a.shape[0]
    a = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4                              # soften noise
    dy = np.abs(a[2:] - a[:-2])                                          # vertical change per pixel
    thr = max(10.0, np.percentile(dy, 90))
    share = (dy > thr).mean(axis=1)                                      # how much of the row is an edge
    smooth = np.convolve(share, np.ones(3) / 3, mode="same")
    lo, hi = int(h * .35), int(h * .85)
    # below the line the ground must be calmer than above it: weight by the calm of the next 15% of rows
    best, br = -1, lo
    for r in range(lo, hi):
        below = dy[r + 2: r + 2 + int(h * .15)].mean() if r + 2 + int(h * .15) < len(dy) else dy[r + 2:].mean()
        above = dy[max(0, r - int(h * .15)): r].mean()
        score = smooth[r] * (1 + max(0.0, (above - below) / (above + 1e-3)))
        if score > best: best, br = score, r
    g = (br + 2) / h
    conf = float(min(1.0, smooth[br] * 3))
    res[f.stem] = {"g": round(g, 3), "conf": round(conf, 2)}
    t = Image.open(f).convert("RGB").resize((320, int(320 * H / W))); d = ImageDraw.Draw(t)
    y = int(g * t.size[1]); d.line([(0, y), (t.size[0], y)], fill=(255, 0, 80), width=2)
    d.text((4, 4), f"{f.stem} g={g:.2f} c={conf:.2f}", fill=(255, 255, 0))
    thumbs.append(t)
json.dump(res, open(out, "w"), indent=0)
cols = 6; tw, th = thumbs[0].size; rows = (len(thumbs) + cols - 1) // cols
S = Image.new("RGB", (cols * tw, rows * th), "white")
for i, t in enumerate(thumbs): S.paste(t, ((i % cols) * tw, (i // cols) * th))
S.save(sheet, quality=80)
print(len(res), "low-confidence:", sum(1 for v in res.values() if v["conf"] < .25))
