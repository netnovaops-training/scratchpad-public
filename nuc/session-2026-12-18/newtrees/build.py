"""12-18 build the new treeline + reflection from the two Gemini halves (out-west / out-east).
Outputs (RGBA masters, Jason 12-18: "save it as a transparent layer"):
  trees-master.png   1536 x (UP + 140): new trees keyed off the green, fading into the reed tops (photo rows 108..128)
  full-aligned.png   1536 x (UP + 446): both halves aligned to the photo and joined (for the reflection band)
Join: halves aligned (scale .99, dx -2, dy -4 from align.py), joined at the column in x 620..740 where the trees are lowest,
soft over 40 px. Usage: py -3.12 -I build.py"""
import numpy as np
from PIL import Image
UP, S, DX, DY = 80, .99, -2, -4
BOX = {"west": (0, 760), "east": (600, 1536)}
H = UP + 446
def aligned(name):
    a = Image.open(f"in-{name}.png"); w, h = a.size
    o = Image.open(f"out-{name}.png").convert("RGB").resize((round(w * S), round(h * S)), Image.LANCZOS)
    o = np.asarray(o, float) / 255
    o = np.pad(o, ((8, 8), (8, 8), (0, 0)), mode="edge")         # shifted-out edges: repeat the edge, not green (12-18: a bright column)
    out = o[8 + DY:8 + DY + h, 8 + DX:8 + DX + w]
    return out
def key(im):
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    gr = g - np.maximum(r, b)
    al = 1 - np.clip((gr - .12) / .25, 0, 1)
    im = im.copy(); im[..., 1] = np.where(al < .999, np.minimum(g, np.maximum(r, b) * 1.08 + .02), g)   # despill the edge
    return im, al
F = np.zeros((H, 1536, 3)); A = np.zeros((H, 1536)); Wt = np.zeros((H, 1536))
parts = {}
for n, (x0, x1) in BOX.items():
    im = aligned(n); im, al = key(im); h = im.shape[0]; parts[n] = (x0, x1, im, al, h)
# join column: lowest tree tops (fewest tree pixels in rows 0..UP+40) in both, inside 620..740
xw, xe = parts["west"], parts["east"]
cost = [xw[3][:UP + 40, x - xw[0]].sum() + xe[3][:UP + 40, x - xe[0]].sum() for x in range(620, 741)]
xc = 620 + int(np.argmin(cost)); print("join column", xc)
for n, (x0, x1, im, al, h) in parts.items():
    xs = np.arange(x0, x1); wt = np.clip((xs - (xc - 20)) / 40, 0, 1) if n == "east" else np.clip(((xc + 20) - xs) / 40, 0, 1)
    F[:h, x0:x1] += im * (wt * 1.)[None, :, None]; A[:h, x0:x1] += al * wt[None]; Wt[:h, x0:x1] += wt[None]
F /= np.maximum(Wt, 1e-6)[..., None]; A /= np.maximum(Wt, 1e-6)
Image.fromarray((np.dstack([F, A]) * 255).astype(np.uint8), "RGBA").save("full-aligned.png")
T = UP + 140; tr = A[:T].copy()
fade = np.clip((UP + 128 - np.arange(T)) / 6, 0, 1)             # photo rows 122..128 (a 20-row fade showed the photo's haze as a band)
tr *= fade[:, None]
Image.fromarray((np.dstack([F[:T], tr]) * 255).astype(np.uint8), "RGBA").save("trees-master.png")
chk = Image.new("RGBA", (1536, T), (255, 0, 255, 255)); chk.alpha_composite(Image.open("trees-master.png")); chk.convert("RGB").save("check-trees.png")
print("ok")
