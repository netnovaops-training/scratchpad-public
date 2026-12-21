"""12-19 Jason: "do the sprite work" (ticket P2-UI-living-engine-cut-each-scene-tree: each tree moves on its own, the
hurricane pulls and tugs the background, every scene). Instead of cutting picture layers (inpaint gaps + many layers:
the 12-18 layered beta was too slow), the foliage mask's unused RGB carries a per-piece map the shader reads:
  R = piece phase (0..1), G = bend weight (0 at the piece's base, 1 at its top; flipped for pieces mirrored in the
  water), B = stiffness (0..1). A = the original foliage alpha, unchanged.
Pieces = watershed of the foliage mask on the picture's own edges, seeded on a grid (bigger cells up in the trees,
smaller down in the bank flowers / lilies), so cuts follow crowns and clumps. Maps are blurred so neighbouring pieces
blend at their seams (no tearing). Re-runnable, any scene: py make_treemap.py BASE FOLIAGE WATER OUT [--water-top .265]"""
import argparse, json
import numpy as np, cv2
from PIL import Image
a = argparse.ArgumentParser(); a.add_argument("base"); a.add_argument("fol"); a.add_argument("water"); a.add_argument("out")
a.add_argument("--water-top", type=float, default=.265); a.add_argument("--seed", type=int, default=7); a.add_argument("--trees-to", type=float, default=0); o = a.parse_args()
rng = np.random.default_rng(o.seed)
base = np.array(Image.open(o.base).convert("RGB")); H, W = base.shape[:2]
fol = Image.open(o.fol).convert("RGBA"); FA = np.array(fol.resize((W, H)))[..., 3]
wat = np.array(Image.open(o.water).convert("RGBA").resize((W, H)))[..., 3]
# 12-19 "everything pictured": far treeline trees the old mask missed (top right) join it: dark, green-ish, not sky,
# above the far bank row (--trees-to, fraction of the height); feathered so their edge still blends
if o.trees_to > 0:
    hsv = cv2.cvtColor(base, cv2.COLOR_RGB2HSV); band = np.zeros((H, W), bool); band[: int(o.trees_to * H)] = True
    tree = band & (hsv[..., 2] < 150) & (base[..., 1] >= base[..., 2])
    tree = cv2.morphologyEx(tree.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))); tree = cv2.morphologyEx(tree, cv2.MORPH_CLOSE, np.ones((7, 7)))
    FA = np.maximum(FA, cv2.GaussianBlur(tree.astype(np.float32) * 255, (0, 0), 1.5).astype(np.uint8))
mask = FA > 100
# seeds: one per grid cell that is mostly foliage, at the cell's most-inside pixel
dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
markers = np.zeros((H, W), np.int32); markers[~cv2.dilate(mask.astype(np.uint8), np.ones((5, 5)), 1).astype(bool)] = 1
lab = 2
y = 0
while y < H:
    S = 96 if y < .2 * H else 72 if y < .45 * H else 56            # trees big, flowers/lilies small
    for x in range(0, W, S):
        c = mask[y:y + S, x:x + S]
        if c.mean() > .3:
            d = dist[y:y + S, x:x + S]; j, i = np.unravel_index(np.argmax(d), d.shape)
            cv2.circle(markers, (x + i, y + j), 3, lab, -1); lab += 1
    y += S
edges = cv2.GaussianBlur(base, (0, 0), 2)
lbl = cv2.watershed(edges.copy(), markers.copy())                   # -1 = boundary, 1 = not foliage, >=2 = pieces
lbl[lbl == -1] = 0
R = np.zeros((H, W), np.float32); G = np.zeros_like(R); B = np.zeros_like(R)
pieces = []
for k in range(2, lab):
    m = lbl == k
    if not m.any(): continue
    ys, xs = np.nonzero(m); y0, y1 = ys.min(), ys.max(); h = max(8, y1 - y0)
    cy = ys.mean() / H; inwater = wat[ys, xs].mean() > 128 and cy > o.water_top
    R[m] = rng.random(); B[m] = rng.uniform(.2, .9)
    G[m] = ((ys - y0) / h) if inwater else ((y1 - ys) / h)          # reflections hang down from the shore
    pieces.append({"id": int(k), "box": [int(xs.min()), int(y0), int(xs.max() - xs.min()), int(h)], "water": bool(inwater)})
# pixels on a watershed line or outside any piece: borrow from neighbours, then blur so seams blend
for ch in (R, G, B):
    hole = (lbl <= 1).astype(np.uint8)
    ch[:] = cv2.inpaint((ch * 255).astype(np.uint8), hole, 5, cv2.INPAINT_TELEA) / 255.
R2, G2, B2 = (cv2.GaussianBlur(c, (0, 0), 6) for c in (R, G, B))
out = (np.round(np.dstack([R2, G2, B2]).clip(0, 1) * 31) * (255 / 31)).astype(np.uint8)   # 32 levels: smooth maps, small file
Image.fromarray(np.dstack([out, FA]), "RGBA").save(o.out, optimize=True)
# preview: pieces in random colours over the picture
col = (rng.random((lab + 1, 3)) * 255).astype(np.uint8); pv = base.copy()
sel = lbl >= 2; pv[sel] = (pv[sel] * .45 + col[lbl[sel]] * .55).astype(np.uint8)
Image.fromarray(pv).resize((W // 2, H // 2)).save(o.out.replace(".png", "-preview.jpg"), quality=85)
json.dump({"pieces": len(pieces), "water": sum(p["water"] for p in pieces)}, open(o.out.replace(".png", ".json"), "w"))
print(len(pieces), "pieces;", sum(p["water"] for p in pieces), "in the water;", Image.open(o.out).size)
