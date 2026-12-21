"""merge_masks.py - 12-18: after run_bank2.sh repainted the lake's left bank (pickerelweed, iris, creeping jenny,
a stone rill), refresh the two engine masks there only:
  foliage.png (alpha = sways + takes the season tint): inside the repainted ellipses, green plant matter AND the
    purple/blue flower spikes (they sway on their stems); outside, the old mask is kept unchanged.
  water.png (alpha = water: ripples, reflections, video deltas): adds the rill = dark, low-saturation, smooth pixels
    inside the rill ellipse (E3), so the stream gets the same moving-water shader as the lake.
Usage: py -3.14 merge_masks.py STILL.png OLD_DIR OUT_DIR    (OLD_DIR has foliage.png + water.png)
Outcome: written 2026-12-18."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

still, old, out = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(still).convert("RGB"); W, H = im.size
hsv = np.asarray(im.convert("HSV"), dtype=np.float32)
h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255


def ell(*es):
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    for cx, cy, rx, ry in es: d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(12)), dtype=np.float32) / 255


E3, E1, E2 = (95, 600, 135, 280), (360, 540, 310, 280), (720, 760, 230, 90)
region = ell(E1, E2, E3)
plant = ((h > 45) & (h < 170) & (s > .18) & (v > .12)) | ((h > 200) & (h < 300) & (s > .25) & (v > .15))
pm = np.asarray(Image.fromarray((plant * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
fo = Image.open(f"{old}/foliage.png").convert("RGBA"); fa = np.asarray(fo.getchannel("A"), dtype=np.float32)
na = fa * (1 - region) + pm * region
f2 = Image.new("RGBA", (W, H), (255, 255, 255, 0)); f2.putalpha(Image.fromarray(np.clip(na, 0, 255).astype(np.uint8)))
f2.save(f"{out}/foliage.png")

rill = ell(E3) * ((s < .35) & (v < .45) & (v > .05)).astype(np.float32)
rm = np.asarray(Image.fromarray((rill * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(2)), dtype=np.float32)
wo = Image.open(f"{old}/water.png").convert("RGBA"); wa = np.asarray(wo.getchannel("A"), dtype=np.float32)
w2 = wo.copy(); w2.putalpha(Image.fromarray(np.clip(np.maximum(wa, rm * .9), 0, 255).astype(np.uint8)))
w2.save(f"{out}/water.png")
print("Outcome: foliage + water ->", out, "rill px", int((rm > 128).sum()))
