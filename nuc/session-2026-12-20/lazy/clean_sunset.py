"""Clean sunset cloud cut-outs: drop the faint leftover-sky haze box (low alpha) and the moon speck.
Masters stay untouched; writes sunset-N-c2.webp next to them."""
import sys
import numpy as np
from PIL import Image
def clean(src, dst, lo=40, hi=110):
    im = np.asarray(Image.open(src).convert("RGBA")).astype(float)
    a = im[..., 3].copy()
    t = np.clip((a - lo) / (hi - lo), 0, 1); t = t * t * (3 - 2 * t)          # smoothstep: haze -> 0, cloud body kept
    na = np.where(a >= hi, a, t * hi)
    # leftover sky is blue-grey (blue >= red) and half see-through; real cloud at a sunset is warm (red > blue)
    cool = im[..., 2] >= im[..., 0]
    t2 = np.clip((a - 90) / (190 - 90), 0, 1); t2 = t2 * t2 * (3 - 2 * t2)
    na = np.where(cool & (a < 190), np.minimum(na, t2 * 190), na)
    # moon / specks: small bright blobs far from the cloud body -> cleared by keeping only rows/cols near big alpha mass
    body = na > 128
    ys, xs = np.nonzero(body)
    y0, y1, x0, x1 = ys.min() - 25, ys.max() + 25, xs.min() - 25, xs.max() + 25
    mask = np.zeros_like(na); mask[max(0, y0):y1, max(0, x0):x1] = 1
    na *= mask
    im[..., 3] = na
    Image.fromarray(im.astype(np.uint8), "RGBA").save(dst, "WEBP", quality=88, method=6, exact=False)
    print(src, "haze px removed", int(((a > 0) & (na == 0)).sum()), "->", dst)
for f in sys.argv[1:]: clean(f + ".webp", f + "-c2.webp")
