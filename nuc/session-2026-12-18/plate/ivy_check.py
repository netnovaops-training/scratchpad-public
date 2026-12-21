"""Rebuild check for ivy_sprites.py: plate + every sprite at rest vs the original photo (mean / p99 abs diff in the ivy area)."""
import json, numpy as np
from PIL import Image
o = Image.open("base-v9.webp").convert("RGB"); W, H = o.size; c = Image.open("ivy-plate.webp").convert("RGBA")
for s in json.load(open("lilies/slots.json")):
    sp = Image.open("lilies/" + s["item"]["file"].split("/")[1]).convert("RGBA")
    c.alpha_composite(sp, (round(s["x"] * W - sp.width / 2), round(s["y"] * H - sp.height)))
d = np.abs(np.asarray(c.convert("RGB")).astype(int) - np.asarray(o).astype(int)).max(-1)[int(H * .3):]
print("mean", round(d.mean(), 2), "p99", np.percentile(d, 99), "px>40", int((d > 40).sum()))
c.convert("RGB").crop((0, int(H * .35), int(W * .6), H)).save("ivy-rebuild.jpg", quality=88)
