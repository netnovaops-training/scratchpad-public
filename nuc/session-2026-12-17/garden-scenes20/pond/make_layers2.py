"""make_layers2.py - 12-18 v2 of the ivy-pond sky layers, after the far treeline was repainted whole by Gemini
(Jason: "draw the entire set of trees all over again and then redo the water"; builder: session-2026-12-18/newtrees/).
Replaces make_layers.py's crowns / haze patches (v19-v25): the new trees were keyed off a flat green, so the sky mask is
exact and nothing of the old photo's pale sky edge is left to hide.
Outputs (1536 x (BAND + PH)):
  layers/sky-trees2.webp   RGBA: overhanging branches (outpaint take 1, keyed, colour-matched) over the new treeline
  layers/sky-mask2.png     alpha = where the painter draws sky: the strip, and in the photo rows everything above the
                           reed line except nothing (the new trees are in the tree layer; old trees are painted over)
  layers/sky-rim2.png      empty (the darken rim only hid the old photo's halo)
Usage: py -3.12 -I make_layers2.py"""
import os
import numpy as np
from PIL import Image, ImageFilter
from make_layers_util import treeness
BAND, PH, UP = 256, 140, 80
NT = "D:/scratchpad/nuc/session-2026-12-18/newtrees/"
ERASE = [(660, 140, 905, BAND + PH)]   # the floating bush mid-strip (a box at x 930-1130 sliced the right branch: dropped)
os.makedirs("layers", exist_ok=True)
trees = np.asarray(Image.open(NT + "trees-master.png").convert("RGBA"), float) / 255   # rows: photo row -UP .. UP+140
full = np.asarray(Image.open(NT + "full-aligned.png").convert("RGBA"), float) / 255

def branches(src):
    im = np.asarray(Image.open(src).convert("RGB").crop((0, 0, 1536, BAND + PH)), float) / 255
    t = np.clip((treeness(im) - .5) / .35, 0, 1)
    t[BAND:] *= 1 - full[UP:UP + PH, :, 3]                        # branch tips in the photo rows: only over the new sky
    for x0, y0, x1, y1 in ERASE: t[y0:y1, x0:x1] = 0
    m = t > .8; ref = trees[..., :3][trees[..., 3] > .9]
    for ch in range(3):                                           # colour of the new trees (one light, one palette)
        s = im[..., ch]; mu, sd = s[m].mean(), s[m].std() + 1e-3
        im[..., ch] = np.clip((s - mu) / sd * ref[:, ch].std() + ref[:, ch].mean(), 0, 1) * .85 + s * .15
    im[..., 2] = np.minimum(im[..., 2], im[..., 1] * .78)
    return im, t

def layer(src, out, tre):
    H = BAND + PH; rgb = np.zeros((H, 1536, 3)); al = np.zeros((H, 1536))
    y0 = BAND - UP; n = min(tre.shape[0], H - y0)                 # new trees: under the branches
    rgb[y0:y0 + n] = tre[:n, :, :3]; al[y0:y0 + n] = tre[:n, :, 3]
    b, bt = branches(src)
    if os.path.exists(NT + f"branches-{out}.png"):                 # Gemini-cleaned branches (12-18 "take away the white")
        g = np.asarray(Image.open(NT + f"branches-{out}.png").convert("RGBA"), float) / 255; b, bt = g[..., :3], g[..., 3]
    else:
        bo = Image.fromarray((np.dstack([b, bt]) * 255).astype(np.uint8), "RGBA"); bo.save(f"layers/branches-{out}-raw.png")
    rgb = b * bt[..., None] + rgb * (1 - bt[..., None]); al = np.maximum(al, bt)
    a = Image.fromarray((np.clip(al, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.5))
    o = Image.fromarray((rgb * 255).astype(np.uint8)).convert("RGBA"); o.putalpha(a); o.save(f"layers/{out}.webp", quality=90, method=6)
    o.save(f"layers/{out}-master.png")                            # Jason 12-18: keep the transparent master
    chk = Image.new("RGBA", o.size, (255, 0, 255, 255)); chk.alpha_composite(o); chk.convert("RGB").save(f"layers/check-{out}.png")

layer("sky/summer-11.png", "sky-trees2", trees)
if os.path.exists(NT + "trees-winter-master.png"):
    layer("sky/winter-11.png", "sky-trees2-winter", np.asarray(Image.open(NT + "trees-winter-master.png").convert("RGBA"), float) / 255)
# sky mask: strip all sky; photo rows: sky above the reed line (old trees painted over), the key's own sky below it
ka = full[UP:UP + PH, :, 3]; r = np.arange(PH)[:, None]
pm = np.maximum(1 - ka, np.clip((112 - r) / 8, 0, 1))
mask = np.ones((BAND + PH, 1536)); mask[BAND:] = pm
mk = Image.new("RGBA", (1536, BAND + PH), (255, 255, 255, 0)); mk.putalpha(Image.fromarray((mask * 255).astype(np.uint8))); mk.save("layers/sky-mask2.png")
Image.new("RGBA", (1536, PH), (255, 255, 255, 0)).save("layers/sky-rim2.png")
print("ok", BAND + PH)
