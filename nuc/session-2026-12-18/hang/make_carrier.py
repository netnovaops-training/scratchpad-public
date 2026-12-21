"""12-19 Jason: items hang from foreground branches, each branch carries one kind, ornaments mix in December.
One step from a carrier-branch master to an add-on sprite: trim to alpha, drop specks, shrink to WIDTH px, find hang
points (low tips along the lower edge: per column the lowest solid pixel, local maxima, spread out), save WebP q80
into the add-on folder and add/replace its entry under "carriers" in addon.json.
  py make_carrier.py MASTER ADDON_DIR SPECIES [--width 760] [--points 6]"""
import os, json, argparse
from collections import deque
import numpy as np
from PIL import Image
a = argparse.ArgumentParser(); a.add_argument("master"); a.add_argument("addon"); a.add_argument("species")
a.add_argument("--width", type=int, default=760); a.add_argument("--points", type=int, default=6); o = a.parse_args()
im = Image.open(o.master).convert("RGBA"); A = np.array(im); m = A[..., 3] > 24
lab = np.zeros(m.shape, np.int32); sizes = [0]
for y0, x0 in zip(*np.nonzero(m)):
    if lab[y0, x0]: continue
    n = len(sizes); lab[y0, x0] = n; q = deque([(y0, x0)]); c = 0
    while q:
        y, x = q.popleft(); c += 1
        for yy, xx in ((y+1, x), (y-1, x), (y, x+1), (y, x-1)):
            if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and m[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; q.append((yy, xx))
    sizes.append(c)
keep = [i for i, s in enumerate(sizes) if i and s >= .02 * max(sizes)]
A[..., 3] = np.where(np.isin(lab, keep), A[..., 3], 0)
im = Image.fromarray(A); im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox())
s = o.width / im.width; im = im.resize((o.width, round(im.height * s)), Image.LANCZOS)
al = np.array(im.getchannel("A")) > 128; H, W = al.shape
low = np.array([np.nonzero(al[:, x])[0].max() if al[:, x].any() else -1 for x in range(W)])
cand = [x for x in range(4, W - 4) if low[x] > 0 and low[x] >= low[max(0, x - 12):x + 13].max()]   # local low tips
cand.sort(key=lambda x: -low[x]); pts = []
for x in cand:
    if all(abs(x - p) > W / (o.points + 2) for p in pts): pts.append(x)
    if len(pts) == o.points: break
# 12-19 which side the picture cut the branch off (a flat edge): the add-on puts that side against the frame edge
bt, bl, br = al[0].mean(), al[:, 0].mean(), al[:, -1].mean()
cut = [k for v, k in ((bt, "top"), (bl, "left"), (br, "right")) if v > .03]   # every flat side
attach = sorted([[round(x / W, 3), round((low[x] - 2) / H, 3)] for x in pts])
name = os.path.basename(o.master).rsplit(".", 1)[0] + ".webp"; im.save(os.path.join(o.addon, name), quality=80, method=6)
cf = os.path.join(o.addon, "addon.json"); cfg = json.load(open(cf)); cfg.setdefault("carriers", [])
cfg["carriers"] = [c for c in cfg["carriers"] if c["file"] != name] + [{"file": name, "species": o.species, "ar": round(W / H, 3), "cut": cut, "attach": [[float(x), float(y)] for x, y in attach]}]
json.dump(cfg, open(cf, "w"), indent=1)
print(name, im.size, os.path.getsize(os.path.join(o.addon, name)) // 1024, "KB, cut", cut, "attach", len(attach))
