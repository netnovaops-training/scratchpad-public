"""Cut NASA 2017 eclipse photos (NASA/Carla Thomas, public domain) into transparent corona layers.

Usage: python -I cut_corona.py <in.jpg> <out.webp> [size]
Alpha = brightness of the corona (black sky -> clear); the moon's dark disc stays opaque so it
covers the drawn sun. The json beside it records disc centre/radius as fractions of the frame.
"""
import json, sys
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
size = int(sys.argv[3]) if len(sys.argv) > 3 else 512
im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32) / 255
lum = im.mean(2)
from PIL import ImageDraw
m = Image.fromarray(((lum > .22) * 255).astype(np.uint8), "L").copy()
ImageDraw.floodfill(m, (0, 0), 128)                # sky reachable from the corner
hole = np.asarray(m) == 0                          # what is left dark = the moon's disc
ys, xs = np.nonzero(hole)
cy, cx = ys.mean(), xs.mean()
r = (hole.sum() / np.pi) ** .5
half = int(r * 4)
pad = np.zeros((im.shape[0] + 2 * half, im.shape[1] + 2 * half, 3), np.float32)
pad[half:half + im.shape[0], half:half + im.shape[1]] = im   # black margin keeps the crop square
y0, x0 = int(cy), int(cx)
crop = pad[y0:y0 + 2 * half, x0:x0 + 2 * half]
cl = crop.mean(2)
a = np.clip((cl - .03) / .5, 0, 1) ** .6          # sky noise floor -> 0
h, w = cl.shape
yy, xx = np.mgrid[0:h, 0:w]
rr = np.hypot(yy - (cy - y0 + half), xx - (cx - x0 + half))
disc = np.clip((r - rr) / 2 + .5, 0, 1)             # anti-aliased opaque moon disc
a = np.maximum(a, disc)
edge = np.clip((half - rr) / (half * .25), 0, 1)    # fade the square's corners
a *= edge
# corona light is additive: full-brightness colour, strength in alpha (no dark fringe on blue sky)
rgb = crop / np.maximum(crop.max(2), .02)[..., None] * (1 - disc[..., None]) + np.array([.06, .07, .1]) * disc[..., None]
rgba = np.dstack([rgb, a])
img = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA").resize((size, size), Image.Resampling.LANCZOS)
img.save(out, "WEBP", quality=82, method=6)
json.dump({"disc_r": round(r / (2 * half), 4), "source": src.rsplit("/", 1)[-1],
           "credit": "NASA/Carla Thomas, 2017 total solar eclipse (public domain)"},
          open(out.rsplit(".", 1)[0] + ".json", "w"), indent=1)
print(out, img.size, "disc r frac", round(r / (2 * half), 4))
