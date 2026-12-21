"""12-18 new background trees (Jason: "remove the tree in the background ... make a new layer over what's broken with a
new set of trees"; chose: broken groups only, same outline cleaner, reflection mirrored from the new layer).
Builds the Gemini inputs: per box, GREEN rows above the photo + the photo, its sky (skypack R) painted flat green.
16:9 boxes so Gemini keeps the frame. Usage: py -3.12 -I make_inputs.py"""
import numpy as np
from PIL import Image
P = "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond/"
GREEN, UP = (0, 255, 0), 80
BOXES = {"west": (0, 760), "east": (600, 1536)}   # v3 (Jason: "draw the entire set of trees all over again and then redo the water"): two overlapping halves, joined in the gap x 620-700
photo = np.asarray(Image.open(P + "base-1217.webp").convert("RGB")).copy()
sky = np.asarray(Image.open(P + "skypack-1217.png").convert("RGB"))[..., 0] > 110
# v2: Gemini copied the pale grey halo (old sky the skypack calls "tree"). Green over it too: pixels that are bright
# and grey-blue (low saturation, blue >= green) connected to the sky, grown 3 px.
from PIL import ImageFilter
f = photo.astype(float) / 255; r, g, b = f[..., 0], f[..., 1], f[..., 2]
mx, mn = f.max(-1), f.min(-1); lum, sat = (r + g + b) / 3, (mx - mn) / np.maximum(mx, 1e-3)
haze = (lum > .45) & (sat < .22) & (b >= g - .02)
haze[220:] = False                                          # never in the water (its reflection is grey too)
m = sky.copy()
for _ in range(12):                                          # grow the sky into touching haze
    grown = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    m = m | (grown & haze)
m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(7))) > 0
m[220:] = sky[220:]
photo[m] = GREEN
for name, (x0, x1) in BOXES.items():
    w = x1 - x0; h = round(w * 9 / 16); ph = h - UP
    im = np.zeros((h, w, 3), np.uint8); im[:] = GREEN; im[UP:] = photo[:ph, x0:x1]
    Image.fromarray(im).save(f"in-{name}.png"); print(name, w, h, "photo rows 0..", ph)
