"""finish_tree.py - 12-18 Jason: replace the meadow's lone tree ("too much white in the dark ... an oak or willow",
"put the new tree on high contrast"). Takes one inpaint take and:
1. finds the new tree inside the paint ellipse (not sky-coloured, above the ground line; the trunk foot and grass
   below the line come from the take too), feathered 1.5 px;
2. pastes only that onto the ORIGINAL still, so the sky keeps no ellipse seam;
3. high contrast on the tree only: darker, punchier crown (contrast 1.3 about its own mean, -12% light, +10% sat),
   so the silhouette reads cleanly by day and holds together at night;
4. rebuilds skypack.png in the ellipse: sky = 255 exactly where the final picture is sky (no hull, so no daytime sky
   left inside the crown to glow at night), tree depth = the old tree's median depth.
Keeps base-oldtree.webp / skypack-oldtree.png once. Usage: python finish_tree.py TAKE.png SCENE_DIR"""
import sys, pathlib, numpy as np
from PIL import Image, ImageFilter, ImageEnhance
take, d = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
CX, CY, RX, RY = 801, 150, 215, 125
for a, b in [("base.webp", "base-oldtree.webp"), ("skypack.png", "skypack-oldtree.png")]:
    if not (d / b).exists(): (d / b).write_bytes((d / a).read_bytes())
orig = np.array(Image.open(d / "base-oldtree.webp").convert("RGB")).astype(np.float32)
sp = np.array(Image.open(d / "skypack-oldtree.png").convert("RGB")).astype(np.float32)
new = np.array(Image.open(take).convert("RGB").resize((orig.shape[1], orig.shape[0]))).astype(np.float32)
H, W = orig.shape[:2]
yy, xx = np.mgrid[0:H, 0:W]
ell = ((xx - CX) / RX) ** 2 + ((yy - CY) / RY) ** 2 <= 1
gcols = [np.argmax(sp[:, x, 0] < 128) for x in range(W)]
gl = int(np.percentile(gcols, 90))                     # ground line row (first non-sky row, far right / left)
R, G, B = new[..., 0], new[..., 1], new[..., 2]
lum = .3 * R + .59 * G + .11 * B
skyish = (B > G + 4) & (B > R + 8) & (lum > 115)
tree = ell & ~skyish & (yy < gl + 2)
tree = np.array(Image.fromarray((tree * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 127
# 12-18 Jason "the color and base is out of place": keep the original grass at the foot; only the trunk crosses the
# ground line (a narrow, soft strip under the trunk column)
near = tree & (yy > gl - 30) & (yy < gl + 2)
tx = int(np.median(xx[near])) if near.any() else CX
below = np.zeros_like(ell)   # 12-18 v2: the pasted strip under the trunk read as a dark block; the trunk now ends at the line
m = np.array(Image.fromarray(((tree | below) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))) / 255.
# colour: match the new crown to the old tree's own greens (per-channel mean / spread), so it sits in the scene's light
oldt = ell & (sp[..., 0] < 128) & (yy < gl - 4)
ol = .3 * orig[..., 0] + .59 * orig[..., 1] + .11 * orig[..., 2]
oldt &= ~((orig[..., 2] > orig[..., 1] + 4) & (ol > 115))      # leaves only, not sky seen through the old crown
for c in range(3):
    a, b = new[..., c][tree], orig[..., c][oldt]
    new[..., c] = np.where(tree, (new[..., c] - a.mean()) / (a.std() + 1e-3) * b.std() + b.mean(), new[..., c])
new = new.clip(0, 255)
# high contrast on the tree pixels only
t = Image.fromarray(new.astype(np.uint8))
t = ImageEnhance.Color(ImageEnhance.Brightness(ImageEnhance.Contrast(t).enhance(1.3)).enhance(.88)).enhance(1.1)
tc = np.array(t).astype(np.float32)
k = np.where(tree, 1., 0.)[..., None]
k = np.array(Image.fromarray((k[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)))[..., None] / 255.
painted = new * (1 - k) + tc * k
# 12-18 v2: the old tree must go too. Sky inside the ellipse = that row's own sky colour (median of the old still's
# sky outside the ellipse; the sky here only changes top to bottom) plus a little of its grain, so neither the old
# crown nor the paint seam shows where the new tree is smaller.
base = orig.copy()
oldsky = (sp[..., 0] > 200) & ~ell
rng = np.random.default_rng(7)
for y in range(0, gl):
    row = orig[y][oldsky[y]]
    if len(row) < 20: continue
    med, sd = np.median(row, axis=0), np.clip(row.std(axis=0), 0, 4)
    cols = ell[y]
    base[y, cols] = med + rng.normal(0, 1, (cols.sum(), 1)) * sd * .6
soft = np.array(Image.fromarray((ell & (yy < gl)).astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(6))) / 255.
base = orig * (1 - soft[..., None]) + base * soft[..., None]
out = base * (1 - m[..., None]) + painted * m[..., None]
Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(d / "base.webp", quality=92)
# sky mask: inside the ellipse above the ground line, sky exactly where the final picture is not tree
oldtree_depth = float(np.median(sp[..., 2][ell & (sp[..., 0] < 128) & (yy < gl - 4)]))
above = ell & (yy < gl)
skym = np.where(tree, 0., 255.)
skym = np.array(Image.fromarray(skym.astype(np.uint8)).filter(ImageFilter.GaussianBlur(.7))).astype(np.float32)
sp[..., 0] = np.where(above, skym, sp[..., 0])
sp[..., 1] = np.where(above & tree, 0., np.where(above, 0., sp[..., 1]))
sp[..., 2] = np.where(above & tree, oldtree_depth, np.where(above, 0., sp[..., 2]))
Image.fromarray(sp.clip(0, 255).astype(np.uint8)).save(d / "skypack.png")
print(take.name, "tree px", int(tree.sum()), "ground row", gl, "tree depth", oldtree_depth)
