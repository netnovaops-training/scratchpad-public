"""split_frog.py - 12-17: the frogs touch (one blob), so cut the jumping frog by shape: an ellipse round its body
(-> frog-hop.webp, flies), the reflection band below it (-> frog-refl.webp, fades at take-off) and the rest of the
cluster (-> frog-rest.webp, stays). Numbers = scene px of the front-right frog at the water's edge (frog-crop.png).
Outcome: run 12-17 on ivy-pond; check sheet split-frog.png."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
D = "web/ivy-pond/"
a = np.asarray(Image.open(D + "frogs-layer.webp").convert("RGBA")).astype(float)
def ell(box):
    m = Image.new("L", (a.shape[1], a.shape[0]), 0); ImageDraw.Draw(m).ellipse(box, fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(3)), float) / 255
body = ell((1308, 570, 1432, 634)); refl = ell((1308, 630, 1432, 668)) * (1 - body)
def save(k, name):
    o = a.copy(); o[..., 3] *= k; Image.fromarray(o.astype(np.uint8), "RGBA").save(D + name, quality=90)
save(body, "frog-hop.webp"); save(refl, "frog-refl.webp"); save(1 - body - refl, "frog-rest.webp")
b = Image.open(D + "base.webp").convert("RGBA")
sh = Image.new("RGB", (440 * 2, 190))
x = b.copy(); x.alpha_composite(Image.open(D + "frog-rest.webp")); sh.paste(x.crop((1080, 550, 1520, 740)), (0, 0))
y = b.copy(); y.alpha_composite(Image.open(D + "frog-hop.webp")); sh.paste(y.crop((1080, 550, 1520, 740)), (440, 0))
sh.save("split-frog.png"); print("ok")
