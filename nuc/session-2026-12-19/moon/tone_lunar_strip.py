"""Even out NASA SVS 5472's exposure jump at totality (the video brightens the copper moon ~2x when the
umbra covers it). Totality cells (mostly red, no grey limb) are scaled to sit between the partial-phase
umbra and the video's brightened copper. Usage: python tone_lunar_strip.py <sheet.webp> [gain]"""
import sys
import numpy as np
from PIL import Image
p = sys.argv[1]; g = float(sys.argv[2]) if len(sys.argv) > 2 else .55
im = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32)
C = 256
for i in range(32):
    y, x = (i // 8) * C, (i % 8) * C
    c = im[y:y + C, x:x + C]
    m = c[..., 3] > 200
    r, gch, b = (c[..., k][m].mean() for k in range(3))
    red = r / max(b, 1)
    tot = red > 1.6 and r > 90          # bright copper = the video's brightened totality
    if tot:
        c[..., :3] *= g
    print(i, round(red, 2), round(r), "scaled" if tot else "")
Image.fromarray(im.clip(0, 255).astype(np.uint8), "RGBA").save(p, quality=86, method=6)
