"""12-19 Jason picked the first 5 dome hives ("First 5 are fine": s103 s113 s61 s73 s89). Trim each to its alpha
(drops specks), shrink to TALL px, WebP q80 into the hang add-on, list under addon.json "hives" as {file, w, sw}
(w = share of the branch width; the sprite includes its own twig).
  py make_hives.py ADDON_DIR [--tall 240]"""
import argparse, json, os
import numpy as np
from PIL import Image, ImageFilter
a = argparse.ArgumentParser(); a.add_argument("addon"); a.add_argument("--tall", type=int, default=200); o = a.parse_args()
out = []
for s in (103, 113, 61, 73, 89):
    im = Image.open(f"masters/hang-hive-dome-s{s}.webp").convert("RGBA"); A = np.array(im); A[..., 3][A[..., 3] < 12] = 0
    im = Image.fromarray(A)
    # 12-19 shot: the render's own twig + string read as a hung ornament; keep only the comb: a wide min-filter wipes
    # thin twigs/strings, the box of what survives (+ a margin) is the comb, which then hangs straight off the tip
    q = 4   # masters are ~1400 px wide with ~50 px twigs: filter a quarter-size alpha with a ~1/16-width window
    core = im.getchannel("A").reduce(q).point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.MinFilter(23))
    x0, y0, x1, y1 = (v * q for v in core.getbbox())
    rows = (np.array(core) > 0).sum(1); y0 = max(y0, int(np.argmax(rows >= .45 * rows.max())) * q)   # a thick twig survives the filter: start at the comb's wide rows
    m = 52   # >= the filter half-width (46 px) so comb edges are not clipped
    im = im.crop((max(0, x0 - m), max(0, y0 - m), min(im.width, x1 + m), min(im.height, y1 + m)))
    im = im.crop(im.getchannel("A").getbbox()); k = o.tall / im.height
    im = im.resize((round(im.width * k), o.tall), Image.LANCZOS); n = f"hive-dome-s{s}.webp"
    im.save(os.path.join(o.addon, n), quality=80, method=6)
    out.append({"file": n, "w": round(.42 * im.width / im.height, 3), "sw": 2}); print(n, im.size, os.path.getsize(os.path.join(o.addon, n)) // 1024, "KB")
p = os.path.join(o.addon, "addon.json"); d = json.load(open(p)); d["hives"] = out; d.setdefault("hiveChance", .35)
json.dump(d, open(p, "w"), indent=1)
