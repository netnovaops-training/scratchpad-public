"""12-18 Jason: "put the lilies back" then "make the lilies into their own sprites". The photo's own white lilies
become separate RGBA sprites, cut at their exact spot: alpha = where the ivy-free plate (nolily2) differs from the
original photo. Clumps = connected areas of that difference (grown GROW px; 13 merged the bank into one slab); the far
waterline grass fringe (top 30% of the frame) is not lilies and stays in the plate. Writes:
  ivy-plate.webp  = original photo with only the ivy clumps swapped for the painted ivy-free ground
  lilies/ivy-NN.webp + lilies/slots.json  = one manifest item slot per clump (x = centre, y = base, h = height, photo fractions)
python ivy_sprites.py base-v9.webp base-v9-nolily2.webp"""
import sys, os, json, numpy as np
from PIL import Image, ImageFilter
GROW = int(sys.argv[3]) if len(sys.argv) > 3 else 3          # 13 merged the whole bank into one sprite
orig, clean = (Image.open(p).convert("RGB") for p in sys.argv[1:3]); W, H = orig.size
a, b = np.asarray(orig).astype(np.int16), np.asarray(clean).astype(np.int16)
d = np.abs(a - b).max(-1); d[: int(H * .30)] = 0
soft = np.clip((d - 14) / 26, 0, 1)
grown = np.asarray(Image.fromarray(((d > 30) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(GROW))) > 0
lab = np.zeros((H, W), np.int32); n = 0                                  # flood-fill labelling (no scipy here)
for y0, x0 in zip(*np.nonzero(grown)):
    if lab[y0, x0]: continue
    n += 1; st = [(y0, x0)]; lab[y0, x0] = n
    while st:
        y, x = st.pop()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < H and 0 <= xx < W and grown[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; st.append((yy, xx))
os.makedirs("lilies", exist_ok=True); slots = []; used = np.zeros((H, W), bool); k = 0
TW, TH = int(W * .09), int(H * .10)                                  # big clumps (the near bank is one touching mass) are split
def tent(L, step):                                                    # into overlapping tiles; tent weights sum to 1, so the
    t = np.arange(L) / step                                           # tiles add back to the whole ivy and seams never show
    return [((t >= c) & (t < c + 1)).astype(np.float32) for c in range(int(np.ceil(L / step)))]   # butt-joined: stacked half-alpha tiles thinned at seams (rebuild check 12-18)
def emit(al_np, k_sway=.12, ph=None):
    global k
    if al_np.sum() < 60: return
    al = Image.fromarray((al_np * 255).astype(np.uint8)); bb = al.getbbox()
    if not bb: return
    spr = orig.convert("RGBA"); spr.putalpha(al); spr = spr.crop(bb); k += 1; f = f"ivy-{k:02d}.webp"; spr.save(f"lilies/{f}", quality=88, method=6)
    slots.append({"x": round((bb[0] + bb[2]) / 2 / W, 4), "y": round(bb[3] / H, 4), "h": round((bb[3] - bb[1]) / H, 4), "k": k_sway, **({"ph": ph} if ph is not None else {}),
                  "base": False, "hues": [0], "kinds": ["ground"],
                  "item": {"file": f"beta-ivy/{f}", "kind": "ground", "species": "photo ivy clump", "ar": round(spr.width / spr.height, 4), "ax": .5, "ay": 1}})
WX, WY = tent(W, TW), tent(H, TH)
for i in range(1, n + 1):
    m = lab == i; a0 = m.astype(np.float32)                       # opaque: sprite pixels ARE the photo; soft alpha let painted ground show through
    if (soft * m).sum() < 250: continue
    used |= m; ys, xs = np.nonzero(m)
    if np.ptp(ys) < TH * 1.3 and np.ptp(xs) < TW * 1.3: emit(a0); continue
    for wy in WY:
        if not (wy[ys.min():ys.max() + 1] > 0).any(): continue
        for wx in WX:
            if not (wx[xs.min():xs.max() + 1] > 0).any(): continue
            emit(a0 * wy[:, None] * wx[None, :], .04, round(i * 2.399 % 6.28, 3))   # one clump's tiles sway together, gently, or seams open
mask = Image.fromarray((used * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))
Image.composite(clean, orig, mask)  # plate edge: blur 2 px.save("ivy-plate.webp", quality=90, method=6)
slots.sort(key=lambda s: s["y"]); json.dump(slots, open("lilies/slots.json", "w"), indent=1)
print(k, "ivy sprites of", n, "areas")
