"""split_layer.py - 12-17 (Jason: "the frog jumps into the water and disappears"). Cuts one animal out of a cluster
layer: finds the separate blobs in the alpha, takes the one nearest a point, writes <out>-hop.webp (that animal, full
frame) and <out>-rest.webp (the cluster without it), and prints its box + centre for scene.json.
Usage: py -3 split_layer.py <layer.webp> <near_x> <near_y> <out prefix>
Outcome: frogs-layer.webp 12-17, frog nearest the alligator."""
import sys
import numpy as np
from PIL import Image, ImageFilter

src, nx, ny, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
im = Image.open(src).convert("RGBA"); a = np.asarray(im).copy()
m = Image.fromarray(((a[..., 3] > 90) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))   # break thin bridges
lab = np.zeros(a.shape[:2], int); n = 0; mk = np.asarray(m) > 0
for y, x in zip(*np.nonzero(mk)):                     # flood-fill labelling (small layers: fine without scipy)
    if lab[y, x]: continue
    n += 1; st = [(y, x)]; lab[y, x] = n
    while st:
        cy, cx = st.pop()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = cy + dy, cx + dx
            if 0 <= yy < mk.shape[0] and 0 <= xx < mk.shape[1] and mk[yy, xx] and not lab[yy, xx]:
                lab[yy, xx] = n; st.append((yy, xx))
best = None
for i in range(1, n + 1):
    ys, xs = np.nonzero(lab == i)
    if len(xs) < 150: continue
    d = np.hypot(xs.mean() - nx, ys.mean() - ny)
    print(f"blob {i}: {len(xs)} px centre {xs.mean():.0f},{ys.mean():.0f} dist {d:.0f}")
    if best is None or d < best[0]: best = (d, i)
sel = np.asarray(Image.fromarray(((lab == best[1]) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.5)), float) / 255
hop = a.copy(); hop[..., 3] = (a[..., 3] * sel).astype(np.uint8)
rest = a.copy(); rest[..., 3] = (a[..., 3] * (1 - sel)).astype(np.uint8)
Image.fromarray(hop, "RGBA").save(out + "-hop.webp", quality=90); Image.fromarray(rest, "RGBA").save(out + "-rest.webp", quality=90)
ys, xs = np.nonzero(hop[..., 3] > 60)
print(f"picked blob {best[1]}: box {xs.min()},{ys.min()},{xs.max()},{ys.max()} centre {xs.mean():.0f},{ys.mean():.0f}")
