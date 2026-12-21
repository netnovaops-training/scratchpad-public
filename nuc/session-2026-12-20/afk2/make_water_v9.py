"""12-20 afk2: ivy-pond water mask v9 for base-v9.webp. water-v8.png predates the v9 plate: it stops at a hard line
(x~300) so the open water at the left end, and gaps round the pads, were not water -> the live mirror ended in a hard
edge and stepped blocks there. v9 = v8 OR pixels that look like water (low saturation, not bright white flowers, not
saturated leaf green) and connect to v8's water, within the pond's rows; holes filled, edges softened (~1.5 px).
Usage: make_water_v9.py <base-v9.webp> <water-v8.png> <out.png>"""
import sys
import numpy as np
from PIL import Image, ImageFilter
b = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32) / 255
old = np.asarray(Image.open(sys.argv[2]).convert("RGBA"))[..., 3].astype(np.float32) / 255
H, W = old.shape
bs = np.asarray(Image.fromarray((b * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(2))).astype(np.float32) / 255   # judge colour on a 5x5 average: webp blocks must not decide edges
lum, sat = bs.mean(2), bs.max(2) - bs.min(2)
ys = np.where(old.max(1) > .5)[0]; top, bot = ys.min(), ys.max()   # the pond's rows in v8
r_, g_, b_ = bs[..., 0], bs[..., 1], bs[..., 2]
cand = ((sat < .075) & (lum < .72) & (lum > .12)) \
    | ((b_ >= np.maximum(r_, g_)) & (sat < .16) & (lum < .6)) \
    | ((g_ >= np.maximum(r_, b_)) & (lum < .27) & (sat < .14) & (lum > .08))   # grey, bluish, and the dark far-bank reflection
cand[:max(0, top - 4)] = False; cand[bot + 6:] = False
seed = old > .5
def dil(m):   # 8-neighbour dilation, numpy only
    o = m.copy(); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; return o
def ero(m): return ~dil(~m)
grown, ok = seed.copy(), cand | seed
for _ in range(400):   # grow from v8's water through water-looking pixels only (connected to the pond)
    nxt = dil(grown) & ok
    if (nxt == grown).all(): break
    grown = nxt
grown = dil(ero(grown)) | seed   # opening: drop 1-px whiskers into the flower bank
a = Image.fromarray((grown * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
a = np.maximum(np.asarray(a).astype(np.float32) / 255, old * 0)   # soft edge everywhere
out = np.zeros((H, W, 4), np.uint8); out[..., :3] = 255; out[..., 3] = (a * 255).round().astype(np.uint8)
Image.fromarray(out, "RGBA").save(sys.argv[3], optimize=True)
print("water px old", int((old > .5).sum()), "new", int((a > .5).sum()), "rows", top, bot)
