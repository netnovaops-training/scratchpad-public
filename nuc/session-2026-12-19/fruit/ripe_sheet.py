"""12-19: the hang add-on's ripeness recolour (same maths as addon.js ripen) on a few fruit sprites, 4 stages
side by side on sky blue, to tune by eye. Usage: python ripe_sheet.py <sprite dir> <out.jpg> [over-ripe strength]"""
import glob, sys
import numpy as np
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
OV = float(sys.argv[3]) if len(sys.argv) > 3 else .9
def ripen(a, lv):
    p = a.astype(np.float32); R, G, B, A = p[..., 0], p[..., 1], p[..., 2], p[..., 3]
    mx, mn = p[..., :3].max(-1), p[..., :3].min(-1); c = mx - mn; sat = np.where(mx > 0, c / np.maximum(mx, 1), 0)
    cc = np.maximum(c, 1e-3)
    hu = np.where(mx == R, (G - B) / cc * 60, np.where(mx == G, (2 + (B - R) / cc) * 60, (4 + (R - G) / cc) * 60)); hu = np.where(hu < 0, hu + 360, hu)
    m = (A >= 8) & (sat >= .22) & ~((hu > 68) & (hu < 200))
    k0 = {0: .85, 1: .45, 3: OV}[lv]; k = np.where(m, k0 * np.clip((sat - .22) / .2, 0, 1), 0)
    if lv < 2:
        Y = R * .3 + G * .59 + B * .11
        R2, G2, B2 = R + (Y * .55 + 52 - R) * k, G + (Y * .7 + 88 - G) * k, B + (Y * .3 + 22 - B) * k
    else:
        Y = R * .3 + G * .59 + B * .11; R2, G2, B2 = (R * .75 + Y * .25) * (1 - .32 * k), (G * .75 + Y * .25) * (1 - .5 * k), (B * .75 + Y * .25) * (1 - .58 * k)
    return np.dstack([R2, G2, B2, A]).clip(0, 255).astype(np.uint8)
fs = sorted(glob.glob(src + "/*.webp")); C = 220
sheet = Image.new("RGB", (4 * C, len(fs) * C), (125, 165, 215))
for j, f in enumerate(fs):
    im = Image.open(f).convert("RGBA"); im.thumbnail((C - 10, C - 10)); a = np.asarray(im)
    for i, lv in enumerate((0, 1, 2, 3)):
        t = Image.fromarray(a if lv == 2 else ripen(a, lv), "RGBA")
        sheet.paste(t, (i * C + (C - t.width) // 2, j * C + (C - t.height) // 2), t)
sheet.save(out, quality=86); print(out, len(fs))
