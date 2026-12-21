"""12-19 Jason: "Can this be done in one step to make the sprites too". One step from master to add-on sprite:
crop (optional box, fractions of the master), trim to the alpha, drop specks (pieces under 2% of the biggest, e.g.
floating bees), shrink, save WebP q80 into the add-on folder and add/replace its entry in addon.json.
  py make_sprite.py MASTER ADDON_DIR TALL_PX x y w [--box x0,y0,x1,y1] [--sw DEG]
Drawing stays in the imagine container (ld_core + check_sprite); hanging items are expected to touch the frame top."""
import sys, json, os, argparse
from collections import deque
import numpy as np
from PIL import Image
a = argparse.ArgumentParser(); a.add_argument("master"); a.add_argument("addon"); a.add_argument("tall", type=int)
a.add_argument("x", type=float); a.add_argument("y", type=float); a.add_argument("w", type=float)
a.add_argument("--box"); a.add_argument("--sw", type=float); o = a.parse_args()
im = Image.open(o.master).convert("RGBA")
if o.box:
    x0, y0, x1, y1 = [float(v) for v in o.box.split(",")]; W, H = im.size
    im = im.crop((round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H)))
A = np.array(im); m = A[..., 3] > 24; lab = np.zeros(m.shape, np.int32); sizes = [0]
for y0, x0 in zip(*np.nonzero(m)):                       # flood-fill pieces (no scipy on this python)
    if lab[y0, x0]: continue
    n = len(sizes); lab[y0, x0] = n; q = deque([(y0, x0)]); c = 0
    while q:
        y, x = q.popleft(); c += 1
        for yy, xx in ((y+1, x), (y-1, x), (y, x+1), (y, x-1)):
            if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and m[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; q.append((yy, xx))
    sizes.append(c)
keep = [i for i, s in enumerate(sizes) if i and s >= .02 * max(sizes)]
A[..., 3] = np.where(np.isin(lab, keep) | (A[..., 3] <= 24) & (lab == 0), A[..., 3], 0)
im = Image.fromarray(A); im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
s = o.tall / im.height; im = im.resize((round(im.width * s), o.tall), Image.LANCZOS)
name = os.path.basename(o.master).replace("-FAIL", "").rsplit(".", 1)[0] + ".webp"
im.save(os.path.join(o.addon, name), quality=80, method=6)
cf = os.path.join(o.addon, "addon.json"); cfg = json.load(open(cf))
e = {"file": name, "x": o.x, "y": o.y, "w": o.w}
if o.sw is not None: e["sw"] = o.sw
cfg["sprites"] = [x for x in cfg["sprites"] if x["file"] != name] + [e]
json.dump(cfg, open(cf, "w"), indent=1)
print(name, im.size, os.path.getsize(os.path.join(o.addon, name)) // 1024, "KB, pieces kept", len(keep), "of", len(sizes) - 1)
