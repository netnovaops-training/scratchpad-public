"""12-18 Jason: "the back left of the pond ... still artifacts of the old trees?" Yes: left of x 300 (outside the
editable water mask) the old painted reflection stayed: a pale band with a straight edge and a dark old-tree blob.
Repaint that corner's water with the pond's own per-row sky-water colour + faint texture, feathered into the mirror at
x 300-330 and kept off the flowers/leaves of the near bank. In: base-v8.webp, water-v8.png. Out: base-v9.webp, left-cmp.png."""
import numpy as np
from PIL import Image, ImageFilter
base = np.asarray(Image.open("base-v8.webp").convert("RGB")).astype(np.float32); H, W, _ = base.shape
wm = np.asarray(Image.open("water-v8.png"))[..., 3].astype(np.float32) / 255
R0, R1, X0, X1 = 200, 372, 140, 335
clean = np.zeros((H, 3), np.float32)
for r in range(R0, R1):
    sel = wm[r] > .5
    if sel.sum() < 30: continue
    px = base[r][sel]; l = px.mean(1); clean[r] = np.median(px[l >= np.percentile(l, 70)], 0)
rows = [r for r in range(R0, R1) if clean[r].any()]
for c in range(3): clean[R0:R1, c] = np.interp(np.arange(R0, R1), rows, clean[rows, c])
k = np.ones(15) / 15
for c in range(3): clean[R0:R1, c] = np.convolve(np.pad(clean[R0:R1, c], 7, mode="edge"), k, "valid")
blur = np.asarray(Image.fromarray(base.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
tex = np.clip(base - blur, -10, 10) * .4
B = base[R0:R1, X0:X1]; mx, mn = B.max(2), B.min(2); lum = B.mean(2); sat = (mx - mn) / (mx + 1)
g = B[..., 1]; rb = np.maximum(B[..., 0], B[..., 2])
bank = (lum > 178) | ((g - rb > 14) & (sat > .22))                # white flowers, bright leaves of the near bank
bank = np.asarray(Image.fromarray((bank * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))).astype(np.float32) / 255
m = 1 - np.asarray(Image.fromarray((bank * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
xs = np.arange(X0, X1)[None, :]; ys = np.arange(R0, R1)[:, None]
line = 238 + (xs - 150) * (120 / 165)                            # near-bank edge: (150,238) -> (315,358)
m = m * np.clip((line - ys) / 8, 0, 1)
m = m * np.clip((X1 - xs) / 30, 0, 1)                             # fade into the mirror on the right
m = m * np.clip((ys - 236) / 14, 0, 1)                            # keep the dark reed reflection under the far shore
m = m * np.clip((R1 - 6 - ys) / 20, 0, 1)
new = clean[R0:R1][:, None, :] + tex[R0:R1, X0:X1]
# a soft darker band right under the shore so it reads as the reeds' reflection, not a hole
new = new * (1 - .18 * np.clip((262 - ys) / 26, 0, 1))[..., None]
out = base.copy(); out[R0:R1, X0:X1] = B * (1 - m[..., None]) + new * m[..., None]
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save("base-v9.webp", quality=92)
a = Image.fromarray(base.astype(np.uint8)).crop((150, 150, 700, 380)); b = Image.open("base-v9.webp").crop((150, 150, 700, 380))
c = Image.new("RGB", (550, 460)); c.paste(a, (0, 0)); c.paste(b, (0, 230)); c.resize((1100, 920)).save("left-cmp.png")
