"""automask.py - Garden Live 1/7 (12-17): masks for one scene still, by colour (no model, runs on the PC CPU).
Why: the CSS season tint must touch only leaves/grass (mask-image), and bugs must dip only on open water.
A colour key is enough for these painted scenes and costs nothing; Grounding DINO + SAM stays the fallback
for scenes where colour fails (planned 1/7, not needed if this passes the eye check).
Usage: py -3 automask.py STILL.png OUTDIR NAME
Writes OUTDIR/NAME-foliage.png (white = green plant matter, soft edge), NAME-water.png (white = open water:
low-saturation grey/blue, not green, below the far bank), and NAME-dips.json (120 random water points, % of
width/height, where bug sprites may touch down).
Outcome: written 2026-12-17; eye-checked on ivy-pond-summer (see README).
"""
import json, random, sys
import numpy as np
from PIL import Image, ImageFilter

src, outdir, name = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(src).convert("RGB")
hsv = np.asarray(im.convert("HSV"), dtype=np.float32)
h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
green = (h > 55) & (h < 170) & (s > 0.18) & (v > 0.12)
fol = Image.fromarray((green * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(3))
# CSS mask-image reads ALPHA, not brightness (12-17: an opaque black/white PNG tinted the whole picture):
# save white with the mask as alpha, so leaves = opaque, everything else = transparent.
fol_rgba = Image.new("RGBA", fol.size, (255, 255, 255, 0)); fol_rgba.putalpha(fol)
fol_rgba.save(f"{outdir}/{name}-foliage.png")

H, W = green.shape
rows = np.arange(H)[:, None] / H
cols = np.arange(W)[None, :] / W
water = (~green) & (s < 0.22) & (v > 0.25) & (v < 0.85) & (rows > 0.22) & (rows < 0.75) & (cols > 0.12)  # cols: skip the gravel path
wm = Image.fromarray((water * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(5))
wm.save(f"{outdir}/{name}-water.png")
ys, xs = np.nonzero(np.asarray(wm) > 127)
random.seed(7)
pick = random.sample(range(len(xs)), min(120, len(xs)))
json.dump([[round(xs[i] / W * 100, 2), round(ys[i] / H * 100, 2)] for i in pick], open(f"{outdir}/{name}-dips.json", "w"))
print(f"Outcome: foliage {green.mean():.0%}, water {np.mean(np.asarray(wm) > 127):.0%}, dips {len(pick)}")
