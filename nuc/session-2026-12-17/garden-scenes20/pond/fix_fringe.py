"""fix_fringe.py - 12-18 Jason "There still blue haze around some stuff": the 12-17 photo's leaf edges next to the sky
still hold the old bright sky (a pale rim, glowing at night once the sky is repainted). Within ~12 px of the sky, a
leaf pixel brighter than the darkest leaves around it is pulled toward them; texture stays, the rim goes.
Usage: python fix_fringe.py IN OUT  (uses skypack-1217.png)"""
import sys
import numpy as np
from PIL import Image, ImageFilter
src, dst = sys.argv[1:3]
im = Image.open(src).convert("RGB"); a = np.asarray(im, float)
sky = np.asarray(Image.open("skypack-1217.png").convert("RGB"), float)[..., 0] > 110
near = np.asarray(Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.GaussianBlur(3)), float) / 255
dark = np.asarray(im.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(2)), float)
lum = a.mean(-1); dl = dark.mean(-1)
w = np.clip((lum - dl - 12) / 50, 0, 1) * near * (~sky)
b = a.copy(); b[..., 2] = np.minimum(b[..., 2], np.maximum(b[..., 0], b[..., 1]) * 1.04)   # no blue cast at the rim
out = b * (1 - w[..., None]) + (dark * .85 + b * .15) * w[..., None]
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dst, quality=92)
print("ok", round(float(w.mean()), 4))
