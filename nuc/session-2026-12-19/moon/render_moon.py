"""12-19 Jason "a more realistic ... image of the moon": render the near side of NASA's LROC colour map (public domain,
SVS 4720, equirectangular, lon 0 at the centre) as an orthographic disc, 512 px RGBA WebP, soft 1 px edge, a touch of
limb darkening and contrast. Usage: python render_moon.py <map.jpg> <out.webp>"""
import sys
import numpy as np
from PIL import Image

src = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32) / 255
H, W = src.shape[:2]
N = 512
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
x = (xx + .5) / N * 2 - 1
y = 1 - (yy + .5) / N * 2
r2 = x * x + y * y
z = np.sqrt(np.clip(1 - r2, 0, 1))
lat = np.arcsin(np.clip(y, -1, 1))
lon = np.arctan2(x, z)
u = (lon / (2 * np.pi) + .5) * W - .5
v = (.5 - lat / np.pi) * H - .5
u0 = np.clip(np.floor(u).astype(int), 0, W - 2); v0 = np.clip(np.floor(v).astype(int), 0, H - 2)
fu = (u - u0)[..., None]; fv = (v - v0)[..., None]
c = (src[v0, u0] * (1 - fu) * (1 - fv) + src[v0, u0 + 1] * fu * (1 - fv) + src[v0 + 1, u0] * (1 - fu) * fv + src[v0 + 1, u0 + 1] * fu * fv)
c = c * (.82 + .18 * z[..., None])                 # mild limb darkening
m = c.mean()
c = np.clip((c - m) * 1.15 + m, 0, 1)              # a little more maria / highland contrast
g = c.mean(-1, keepdims=True); c = g + (c - g) * .45   # the colour map is strongly tinted; real moon is near grey
c = np.clip(c ** .78 * 1.12, 0, 1)                 # brighter: a full moon reads near white to the eye
a = np.clip((1 - np.sqrt(r2)) * N / 2 + .5, 0, 1)  # 1 px soft edge
out = np.dstack([c * 255, a * 255]).astype(np.uint8)
Image.fromarray(out, "RGBA").save(sys.argv[2], quality=90, method=6)
print("saved", sys.argv[2])
