"""cutout_tree.py - 12-18: put a tree painted on plain white into a scene still and rebuild its sky mask.
Jason 12-18 on the meadow tree: "too much white in the dark", "the color and base is out of place", "high contrast
background so the cutting can be removed", "the base is not long enough", "and it touch the ground".
Steps:
1. key the white background out (distance from white -> alpha), take back the white spill from the edge pixels;
2. scale so the crown is about as wide as the old tree, trunk foot centred on the old trunk, sunk a few px into the
   grass; the grass in front covers the foot (alpha fades over the last rows) and a soft contact shadow sits under it;
3. match the crown colour to the old tree's greens, then high contrast on the tree only;
4. the old tree is painted out first: inside its ellipse each sky row gets that row's own sky colour;
5. skypack.png: sky = 255 * (1 - tree alpha) above the ground line, tree depth = the old tree's median depth.
Reads base-oldtree.webp / skypack-oldtree.png from SCENE_DIR (the originals), writes base.webp / skypack.png there.
Usage: python cutout_tree.py PLAIN.png SCENE_DIR [crown_width_px]"""
import sys, pathlib, numpy as np
from PIL import Image, ImageFilter, ImageEnhance

src, d = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
WANT = int(sys.argv[3]) if len(sys.argv) > 3 else 400
CX, CY, RX, RY = 801, 150, 215, 125          # the old tree's paint ellipse (full-image px, 1536x832)
orig = np.array(Image.open(d / "base-oldtree.webp").convert("RGB")).astype(np.float32)
sp = np.array(Image.open(d / "skypack-oldtree.png").convert("RGB")).astype(np.float32)
H, W = orig.shape[:2]
yy, xx = np.mgrid[0:H, 0:W]
ell = ((xx - CX) / RX) ** 2 + ((yy - CY) / RY) ** 2 <= 1
gl = int(np.percentile([np.argmax(sp[:, x, 0] < 128) for x in range(W)], 90))   # ground line row
# 12-18: the horizon curves. Local ground row per column: the first non-sky row, read beside the old tree and
# straight-line joined across it (inside, the old tree hides the true line)
g = np.array([np.argmax(sp[:, x, 0] < 128) for x in range(W)], dtype=np.float32)
L0, L1 = CX - 230, CX + 230
g[L0:L1] = np.interp(np.arange(L0, L1), [L0 - 1, L1], [g[L0 - 1], g[L1]])
G = g[None, :].repeat(H, axis=0)

def bl(x, r=6):
    """Blur a float array: three box passes (PIL cannot blur float images)."""
    x = x.astype(np.float64)
    for _ in range(3):
        for ax in (0, 1):
            c = np.cumsum(np.pad(x, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode="edge"), axis=ax)
            x = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return x

# 1. key
pl = np.array(Image.open(src).convert("RGB")).astype(np.float32)
dist = (255 - pl).max(axis=2)
a = np.clip((dist - 14) / 40, 0, 1)
plum = .3 * pl[..., 0] + .59 * pl[..., 1] + .11 * pl[..., 2]
a = np.where((plum > 150) & (pl[..., 2] >= pl[..., 1] - 2), 0, a)   # pale grey-blue light between branches = background
a = np.array(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))).astype(np.float32) / 255
ys, xs = np.nonzero(a > .5)
y0, y1 = np.percentile(ys, [.2, 99.9]).astype(int); x0, x1 = np.percentile(xs, [.2, 99.8]).astype(int)
a[:y0], a[y1 + 1:], a[:, :x0], a[:, x1 + 1:] = 0, 0, 0, 0          # specks far outside the tree
col = np.where(a[..., None] > .02, (pl - (1 - a[..., None]) * 255) / np.maximum(a[..., None], .02), 0).clip(0, 255)
# the painted ground shadow: wide, thin rows at the bottom. Drop rows from the bottom while they are much wider than
# the trunk just above them (the trunk is the narrowest band in the lower third).
widths = (a > .5).sum(axis=1)
lo = int(y0 + (y1 - y0) * .66)
trunk_w = max(4, int(np.percentile(widths[lo:y1 + 1][widths[lo:y1 + 1] > 0], 10)))
while y1 > lo and widths[y1] > trunk_w * 2.2: a[y1] = 0; y1 -= 1
rgba = np.dstack([col, a * 255]).astype(np.uint8)
im = Image.fromarray(rgba).crop((x0, y0, x1 + 1, y1 + 1))
# crown width = widest row in the top 70%; scale to WANT
aa = np.array(im)[..., 3] > 127
crown_w = max(aa[r].sum() for r in range(int(aa.shape[0] * .7))) or aa.shape[1]
k = min(WANT / max(aa.shape[1], crown_w), (gl - 28) / aa.shape[0])   # crown never touches the frame top
im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
t = np.array(im).astype(np.float32)
ta = t[..., 3] / 255
foot = np.nonzero(ta[-max(3, int(ta.shape[0] * .04)):].mean(axis=0) > .3)[0]
fx = int(foot.mean()) if len(foot) else ta.shape[1] // 2

# 3. colour match to the old tree's leaves, then high contrast
oldt = ell & (sp[..., 0] < 128) & (yy < gl - 4)
ol = .3 * orig[..., 0] + .59 * orig[..., 1] + .11 * orig[..., 2]
oldt &= ~((orig[..., 2] > orig[..., 1] + 4) & (ol > 115))
solid = ta > .6
for c in range(3):
    s0, s1 = t[..., c][solid], orig[..., c][oldt]
    t[..., c] = (t[..., c] - s0.mean()) / (s0.std() + 1e-3) * s1.std() + s1.mean()
rgb = Image.fromarray(t[..., :3].clip(0, 255).astype(np.uint8))
rgb = ImageEnhance.Color(ImageEnhance.Brightness(ImageEnhance.Contrast(rgb).enhance(1.3)).enhance(.88)).enhance(1.1)
t[..., :3] = np.array(rgb).astype(np.float32)
t[..., 2] = np.minimum(t[..., 2], t[..., 1] * .92)   # shade under the crown came out grey-blue: leaves are never bluer than green

# 4. old tree out: clean sky rows inside the ellipse
base = orig.copy()
# the old tree's whole footprint (its hull from the old mask, grown 10 px) joins the ellipse: no scraps left at its edge
oldfoot = np.array(Image.fromarray(((sp[..., 0] < 128) & (yy < G - 1) & (np.abs(xx - CX) < 260)).astype(np.uint8) * 255)
                   .filter(ImageFilter.MaxFilter(21))) > 127
ell = ell | oldfoot
oldsky = (sp[..., 0] > 200) & ~ell
rng = np.random.default_rng(7)
for y in range(gl):
    row = orig[y][oldsky[y]]
    if len(row) < 20: continue
    cols = ell[y] & (y < g)
    base[y, cols] = np.median(row, axis=0) + rng.normal(0, 1, (cols.sum(), 1)) * np.clip(row.std(axis=0), 0, 4) * .6
soft = np.array(Image.fromarray((ell & (yy < G)).astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(6))) / 255.
base = orig * (1 - soft[..., None]) + base * soft[..., None]

# 2. place: foot centre on the old trunk, sunk SINK px into the grass, grass covers the last rows
SINK = 6
# 12-18: stand the new trunk exactly on the old trunk's foot (the darkest run just above the line), so it covers it
rowl = ol[gl - 3, CX - 120:CX + 120]
TX = CX - 120 + int(np.argmin(np.convolve(rowl, np.ones(9) / 9, mode="same")))
px, py = TX - fx, gl + SINK - t.shape[0]
A = np.zeros((H, W)); C = np.zeros((H, W, 3))
ys0, xs0 = max(0, py), max(0, px)
ys1, xs1 = min(H, py + t.shape[0]), min(W, px + t.shape[1])
A[ys0:ys1, xs0:xs1] = t[ys0 - py:ys1 - py, xs0 - px:xs1 - px, 3] / 255
C[ys0:ys1, xs0:xs1] = t[ys0 - py:ys1 - py, xs0 - px:xs1 - px, :3]
fade = np.clip((gl + SINK - yy) / (SINK + 2), 0, 1)                 # 1 above the line, 0 at the sunk foot
A = np.where(yy > gl - 2, A * fade, A)
# solid crown: close the small see-through gaps (they showed day sky, or stars at night) with a dark leaf shade
Af = np.array(Image.fromarray((A * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))) / 255.
Af = np.where(yy > gl - 2, np.minimum(Af, fade), Af)
inner = bl(A, 8) > .72                       # only gaps deep inside the crown; the outline keeps its own shape
Af = np.where(inner, Af, A)
gap = np.clip(Af - A, 0, 1)
# shade = the nearby SOLID leaves' colour (blur of colour x solid / blur of solid), darkened: never the keyed edge
# colours, which came out bluish
sol = (A > .9).astype(np.float32)
num = np.dstack([bl(C[..., c] * sol) for c in range(3)]); den = bl(sol)[..., None]
shade = num / np.maximum(den, 1e-3) * .6
semi = (A < .9)[..., None]
C = np.where(semi, (C * A[..., None] + shade * (np.maximum(Af, A) - A)[..., None]) / np.maximum(np.maximum(Af, A), 1e-3)[..., None], C)
A = np.maximum(A, Af)
# contact shadow on the grass: a soft dark ellipse under the trunk + a wide faint one under the crown
sh = np.zeros((H, W))
tw = max(10, len(foot) * k if len(foot) else 20)
sh += .55 * np.exp(-(((xx - TX) / (tw * 1.4)) ** 2 + ((yy - gl - 3) / 3.5) ** 2))
sh += .10 * np.exp(-(((xx - TX) / (WANT * .3)) ** 2 + ((yy - gl - 6) / 5) ** 2))
sh = sh * np.clip((yy - gl + 1) / 4, 0, 1)   # fades in below the line: no hard band on the horizon
base = base * (1 - .6 * np.clip(sh, 0, 1))[..., None]
out = base * (1 - A[..., None]) + C * A[..., None]
Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(d / "base.webp", quality=92)

# 5. sky mask
depth = float(np.median(sp[..., 2][ell & (sp[..., 0] < 128) & (yy < gl - 4)]))
zone = (ell | (A > .02)) & (yy < G)
sp[..., 0] = np.where(zone, 255 * (1 - A), sp[..., 0])
sp[..., 1] = np.where(zone, 0, sp[..., 1])
sp[..., 2] = np.where(zone, np.where(A > .5, depth, 0), sp[..., 2])
Image.fromarray(sp.clip(0, 255).astype(np.uint8)).save(d / "skypack.png")
print(src.name, f"scale {k:.2f}, tree {t.shape[1]}x{t.shape[0]} px, foot x {fx}, ground row {gl}")
