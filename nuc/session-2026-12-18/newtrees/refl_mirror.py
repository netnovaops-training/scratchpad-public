"""12-18 Jason "some of the reflections look off still on the far back": Gemini painted the far-tree reflection, so it
did not match the trees (one blob under separate trees, gaps missing). Replace it with a true mirror of the new trees
(trees-master.png, photo rows -80..139) about a line 45 rows above each column's far shore (from the original photo:
tree tops at ~0-60 reflect down to ~290-350). Water under it = per-row sky-reflection colour from the picture's own
clean water + its fine texture. Output base-v6.webp + compare-refl.png (old | new). Only water pixels change."""
import numpy as np
from PIL import Image, ImageFilter
UP = 80
base = np.asarray(Image.open("up/base-v5.webp").convert("RGB")).astype(np.float32)
H, W, _ = base.shape
wm = np.asarray(Image.open("up/water-v5.png"))[..., 3].astype(np.float32) / 255
tm = np.asarray(Image.open("trees-master.png")).astype(np.float32)          # 220 rows = photo rows -80..139
tc, ta = tm[..., :3], tm[..., 3] / 255
lum = base.mean(2)
# far shore per column (first water row), smoothed; columns with no water near the top use the neighbours
top = np.array([np.argmax(wm[:, x] > .5) if (wm[:400, x] > .5).any() else -1 for x in range(W)], np.float32)
ok = top > 0; xs = np.arange(W); top = np.interp(xs, xs[ok], top[ok])
top = np.convolve(np.pad(top, 40, mode="edge"), np.ones(81) / 81, "valid")
# where reeds hide the far shore (right end) the first water row is far lower than the real shoreline: cap it,
# or the mirror line drops and the reflection runs down in a long diagonal
M = np.minimum(top, 224) - 45
# clean water: per row, the brighter half of the water pixels (sky reflection), smoothed down the rows
R0, R1 = 196, 430
clean = np.zeros((H, 3), np.float32)
for r in range(R0, R1):
    sel = wm[r] > .5
    if sel.sum() < 30: continue
    px = base[r][sel]; l = px.mean(1); clean[r] = np.median(px[l >= np.percentile(l, 70)], 0)
rows = [r for r in range(R0, R1) if clean[r].any()]
for c in range(3): clean[R0:R1, c] = np.interp(np.arange(R0, R1), rows, clean[rows, c])
k = np.ones(15) / 15
for c in range(3): clean[R0:R1, c] = np.convolve(np.pad(clean[R0:R1, c], 7, mode="edge"), k, "valid")
# fine texture of the old water (high-pass), kept faint so it does not reprint the old reflection
blur = np.asarray(Image.fromarray(base.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
tex = np.clip(base - blur, -12, 12) * .5
# mirrored trees: water row y shows tree row 2M - y (photo coords) -> master row + UP; small ripple sideways
out = base.copy()
yy = np.arange(R0, R1)[:, None].astype(np.float32)
src = 2 * M[None, :] - yy + UP                                               # master row (float)
dx = np.sin(yy * .9) * .8 + np.sin(yy * .31 + xs[None, :] * .02) * .6       # ripple: rows shift a little
sx = np.clip(np.round(xs[None, :] + dx), 0, W - 1).astype(int)
si = np.clip(np.round(src), 0, 219).astype(int)
# only the trees: master rows past photo row 115 are the meadow (master faded into the photo there)
inside = np.clip((UP + 122 - src) / 7, 0, 1) * (src >= 0)
col = tc[si, sx]; al = ta[si, sx] * inside * .9
# reflections are darker and a touch bluer than the trees; the near part (far from the shore) a bit weaker
col = col * .62 + clean[R0:R1][:, None, :] * .12
d = yy - top[None, :]
al = al * np.clip(d / 4, 0, 1) * (1 - .25 * np.clip((d - 60) / 120, 0, 1))
al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255
# reflection fades out toward the sides of the editable water (no hard diagonal at the right end)
wide = np.asarray(Image.fromarray((wm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(35))).astype(np.float32) / 255
al = al * np.clip((wide[R0:R1] - .35) / .4, 0, 1)
water = clean[R0:R1][:, None, :] + tex[R0:R1]
new = water * (1 - al[..., None]) + col * al[..., None]
# blend back into the untouched picture at the bottom of the band; only water pixels change
fade = np.clip((R1 - 15 - yy) / 25, 0, 1)[..., None]
# soft edges: the editable water area has straight sides (x 300 / 1420), so the change fades out over ~25 px there
soft = np.asarray(Image.fromarray((wm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))).astype(np.float32) / 255
soft = np.clip((soft - .5) * 2, 0, 1) * wm
m = soft[R0:R1][..., None] * fade
out[R0:R1] = base[R0:R1] * (1 - m) + new * m
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save("up/base-v6.webp", quality=92)
a = Image.fromarray(base.astype(np.uint8)).crop((0, 60, W, 440)); b = Image.open("up/base-v6.webp").crop((0, 60, W, 440))
cmp_ = Image.new("RGB", (W, 760)); cmp_.paste(a, (0, 0)); cmp_.paste(b, (0, 380)); cmp_.save("compare-refl.png")
print("ok", float(M.min()), float(M.max()))
