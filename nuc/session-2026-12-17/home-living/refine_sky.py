"""refine_sky.py - 12-18 Jason: "the tree on the first one ... has too much white in the dark" (meadow at night).
Cause: skypack.png's sky channel (R) is a rounded hull around each tree, so the pale daytime sky seen through gaps in
the canopy is not sky to the shader: it never gets the night recolour and glows white. Fix: inside the trees (R low,
above the ground line) mark sky-coloured pixels (blue-dominant, bright) as sky, softened 1 px. Writes skypack.png in
place after keeping skypack-hull.png. Usage: python refine_sky.py SCENE_DIR"""
import sys, pathlib, numpy as np
from PIL import Image, ImageFilter
d = pathlib.Path(sys.argv[1])
keep = d / "skypack-hull.png"
src = keep if keep.exists() else d / "skypack.png"
sp = Image.open(src).convert("RGB"); 
if not keep.exists(): sp.save(keep)
a = np.array(sp).astype(np.float32)
b = np.array(Image.open(d / "base.webp").convert("RGB")).astype(np.float32)
R, G, B = b[..., 0], b[..., 1], b[..., 2]
lum = .3 * R + .59 * G + .11 * B
skyish = (B > G + 6) & (B > R + 12) & (lum > 120)
H = a.shape[0]
cols = np.where(a[..., 0] > 127, 1, 0)
ground = np.array([np.argmax(cols[:, x] == 0) if cols[:, x].any() else 0 for x in range(a.shape[1])])  # first non-sky row
rows = np.arange(H)[:, None]
# only inside the tree hulls: not sky now, above the ground row near that column (trees stand on the ground line)
gl = np.percentile(ground, 90)
inside = (a[..., 0] < 128) & (rows < gl - 3)
add = (skyish & inside).astype(np.uint8) * 255
m = Image.fromarray(np.maximum(a[..., 0].astype(np.uint8), add)).filter(ImageFilter.GaussianBlur(.8))
a[..., 0] = np.array(m)
Image.fromarray(a.astype(np.uint8)).save(d / "skypack.png")
print(d.name, "gap pixels made sky:", int((add > 0).sum()), "ground row", gl)
