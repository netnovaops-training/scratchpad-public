"""12-18 (second Gemini pass out-mid2: more pads + murk around the stick, middle only) Jason "more ivy pads or murk in the middle of the pond ... a stick in the water sticking out with some moss".
Gemini (out-mid.png) painted them into a 960x540 crop (x 400, y 250 of base-v6). Keep only what is new AND sits on
what was open water: soft diff mask, below the tree reflection. Saves pond-extras-master.png (full 1536x832 RGBA,
transparent elsewhere - reuse it, never re-cut), base-v7.webp, water-v7.png (new pads / weed / stick no longer
ripple as water; the stick's reflection stays water)."""
import numpy as np
from PIL import Image, ImageFilter
X0, Y0 = 400, 250
base = Image.open("../newtrees/up/base-v6.webp").convert("RGB"); W, H = base.size
a = np.asarray(base.crop((X0, Y0, X0 + 960, Y0 + 540))).astype(np.float32)
b = np.asarray(Image.open("out-mid2-960.png").convert("RGB")).astype(np.float32)
wmF = np.asarray(Image.open("../newtrees/up/water-v5.png"))[..., 3].astype(np.float32) / 255
wm = wmF[Y0:Y0 + 540, X0:X0 + 960]
d = np.abs(a - b).mean(2)
# pale pads are close to the grey water in brightness: also count a change in greenness
g = lambda x: x[..., 1] - (x[..., 0] + x[..., 2]) / 2
d = np.maximum(d, np.abs(g(b) - g(a)) * 2.5)
d = np.asarray(Image.fromarray(np.clip(d * 4, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
m = np.clip((d - .22) / .2, 0, 1)
# only on what was open water (shrunk, so existing pad edges never come along), below the tree reflection
wcore = np.asarray(Image.fromarray((wm * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(7))).astype(np.float32) / 255
keep = m[:140, 500:532].copy(); m *= wcore; m[:140] = 0; m[:140, 500:532] = keep * wcore[:140, 500:532]   # 140: Gemini also redrew the
# bottom edge of the tree reflection (keep ours); the stick's top (x 500-532) is the one thing kept up there
# Jason "Not in front, in the middle of the pond": nothing past crop row 300 (the front pad field)
m *= np.clip((300 - np.arange(540)) / 12, 0, 1)[:, None]
m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255
# 12-18 Jason "the weed ones stick out too much ... too much new green that's dark": the duckweed / murk (crop rows
# 222+, not the stick) at 40 %, and the new pads a touch softer (85 %)
rows = np.arange(540)[:, None]; cols = np.arange(960)[None, :]
weed = (rows >= 222) & ~((cols >= 500) & (cols < 532))
m = m * np.where(weed, .4, np.where((cols >= 500) & (cols < 532), 1., .85))
lay = np.zeros((H, W, 4), np.uint8)
lay[Y0:Y0 + 540, X0:X0 + 960, :3] = b.astype(np.uint8); lay[Y0:Y0 + 540, X0:X0 + 960, 3] = (m * 255).astype(np.uint8)
Image.fromarray(lay).save("pond-extras-master.png")
out = Image.alpha_composite(base.convert("RGBA"), Image.fromarray(lay)).convert("RGB"); out.save("base-v7.webp", quality=92)
# water mask: subtract the new solid things; the stick's reflection (under its base) stays water
solid = m.copy()
ys, xs = np.nonzero(m > .5)
stick = (xs > 480) & (xs < 540)
if stick.any():
    base_y = 232   # where the stick meets the water in this crop (its reflection is below)
    solid[base_y:, 480:540] = 0
wnew = wmF.copy(); wnew[Y0:Y0 + 540, X0:X0 + 960] *= (1 - solid)
wa = np.asarray(Image.open("../newtrees/up/water-v5.png")).copy(); wa[..., 3] = (wnew * 255).astype(np.uint8)
Image.fromarray(wa).save("water-v7.png")
out.crop((X0, Y0, X0 + 960, Y0 + 540)).save("check-mid.png")
print("ok, layer px", int((m > .5).sum()))
