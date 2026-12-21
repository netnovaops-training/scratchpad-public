"""ducks_layer.py - 12-17: turn the painted duck row (ducks-31.png, seed 31 = ~14 mallards at the far edge) into
separate resident actors. Layer = pixels that differ from base.webp (ducks + their reflections), soft-edged; then cut
into groups at the gaps between birds (columns with little duck in them), so each group bobs / preens on its own.
Writes web/ivy-pond/duck-<n>.webp (full frame) and prints the actor list for scene.json. Check: ducks-split.png."""
import json
import numpy as np
from PIL import Image, ImageFilter
D = "web/ivy-pond/"
base = np.asarray(Image.open(D + "base.webp").convert("RGB"), float)
im = np.asarray(Image.open("ducks-31.png").convert("RGB").resize((1536, 832)), float)
diff = np.abs(im - base).max(axis=2)
diff = np.asarray(Image.fromarray(np.clip(diff, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), float)
k = np.clip((diff - 16) / 30, 0, 1); k = k * k * (3 - 2 * k)
k[:180] = 0; k[275:] = 0                                   # only the far water band
col = k[195:240].sum(axis=0)                               # duck bodies (not reflections) per column
xs = np.nonzero(col > 2)[0]; x0, x1 = xs.min(), xs.max()
# the painting also changed the water between birds (no empty column), so cut at the quietest column within
# +-18 px of every ~62 px step: groups of 1-2 birds
sm = np.convolve(col, np.ones(5) / 5, mode="same")
cuts = [x0 - 4]
while cuts[-1] + 62 < x1 - 30:
    c = cuts[-1] + 62; w = sm[c - 18:c + 19]; cuts.append(c - 18 + int(w.argmin()))
cuts.append(x1 + 4)
rgba = np.dstack([im, k * 255])
names = []
for i in range(len(cuts) - 1):
    m = np.zeros(k.shape); m[:, cuts[i]:cuts[i + 1]] = 1
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), float) / 255
    o = rgba.copy(); o[..., 3] *= m
    if o[..., 3].sum() < 2000: continue
    n = f"duck-{len(names) + 1}"; Image.fromarray(o.astype(np.uint8), "RGBA").save(D + n + ".webp", quality=90); names.append(n)
sh = Image.fromarray(base.astype(np.uint8)).convert("RGBA")
for n in names: sh.alpha_composite(Image.open(D + n + ".webp"))
sh = sh.convert("RGB").crop((430, 185, 870, 265)).resize((880, 160))
from PIL import ImageDraw
d = ImageDraw.Draw(sh)
for c in cuts: d.line([((c - 430) * 2, 0), ((c - 430) * 2, 160)], fill=(255, 0, 0))
sh.save("ducks-split.png"); print(json.dumps(names), "cuts", [int(c) for c in cuts])
