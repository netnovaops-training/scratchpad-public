# 12-18 Jason: /home garden theme shows ONLY real garden plants (Actual Garden Plants = Garden for All database),
# re-saved in the season's colours: spring brighter green, summer moss, autumn amber, winter bluer.
# Picks each plant's main photo by bloom months (winter: evergreens or Dec-Feb bloom); one small toned WebP
# (no alpha, max 960 px) per plant per season it fits, plus plants.json {season: [file, ...]}.
# Usage: bake_plants.py <current.json> <photo dir> <out dir>    (re-runnable: skips files already made)
import sys, json, pathlib
from PIL import Image, ImageOps
db, src, out = json.load(open(sys.argv[1], encoding="utf-8")), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
TONE = {"spring": (128, 182, 96), "summer": (111, 143, 95), "autumn": (178, 124, 72), "winter": (104, 138, 172)}
MONTHS = {"spring": (2, 3, 4), "summer": (5, 6, 7), "autumn": (8, 9, 10), "winter": (11, 0, 1)}
PULL, LIFT = .38, .08
lists = {s: [] for s in TONE}
for p in db:
    pic = p.get("picture"); f = src / pic if pic else None
    if not f or not f.exists(): continue
    bm = str(p.get("bloom_months") or ""); ever = str(p.get("is_evergreen") or "").lower() in ("evergreen", "semi-evergreen", "1", "yes", "true")   # db uses words
    for s, ms in MONTHS.items():
        blooms = len(bm) == 12 and any(bm[m] != "." for m in ms)
        if not (blooms or (s == "winter" and ever) or (s == "summer" and len(bm) != 12)): continue
        o = out / s / (f.stem + ".webp"); lists[s].append(o.name)
        if o.exists(): continue
        o.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(f).convert("RGB"); im.thumbnail((960, 960))
        tint = ImageOps.colorize(ImageOps.grayscale(im), black=tuple(int(c * .22) for c in TONE[s]), white=(246, 245, 238), mid=TONE[s])
        im = Image.blend(Image.blend(im, tint, PULL), Image.new("RGB", im.size, (244, 243, 236)), LIFT)
        im.save(o, "WEBP", quality=72, method=6)
json.dump(lists, open(out / "plants.json", "w"), indent=0)
print({s: len(v) for s, v in lists.items()})
