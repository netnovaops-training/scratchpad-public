"""12-19 Jason: "apple, oranges, and papayas, and just random fruit" + cherries, nuts, little things that hang.
Picked by eye from fruit_sheet.jpg (left out: walnuts/chestnut odd shapes, beechnuts dry husks, cut or split fruit).
Each pick: trim to alpha, drop faint specks, shrink to TALL px, WebP q80 into the hang add-on; listed under
addon.json "fruit" as {kind: [{file, w, sw}]}: a branch picks ONE kind (Jason: one kind per tree). Re-runnable.
  py make_fruit.py ADDON_DIR [--tall 180]"""
import argparse, json, os
import numpy as np
from PIL import Image
PICKS = {"cherries": [11, 23], "figs": [23], "green-apples": [11], "hawthorn": [23], "hazelnuts": [11, 23], "lemons": [23],
         "mangoes": [11], "mulberries": [11], "oranges": [11, 23], "papayas": [11], "peaches": [23], "plums": [11, 23],
         "pomegranate": [23], "rowan": [23], "avocados": [11, 23], "dragon-fruit": [11], "star-fruit": [11],   # 12-19 second pass
         "red-apples": [11], "grapefruits": [23]}   # 12-19 third pass (left out: s23 apples cut at the top, s11 grapefruit slice)
VINES = {"vine-ivy": [11], "vine-wild": [11]}   # 12-19 Jason "maybe a hanging vine": long trailing pieces from a tip
a = argparse.ArgumentParser(); a.add_argument("addon"); a.add_argument("--tall", type=int, default=180); o = a.parse_args()
fruit = {}
for kind, seeds in PICKS.items():
    for s in seeds:
        src = f"masters/hang-fruit-{kind}-s{s}.webp"
        if not os.path.exists(src): print("missing", src); continue
        im = Image.open(src).convert("RGBA"); A = np.array(im); A[..., 3][A[..., 3] < 12] = 0
        im = Image.fromarray(A); im = im.crop(im.getchannel("A").getbbox()); k = o.tall / im.height
        im = im.resize((max(1, round(im.width * k)), o.tall), Image.LANCZOS); n = f"fruit-{kind}-s{s}.webp"
        im.save(os.path.join(o.addon, n), quality=80, method=6)
        fruit.setdefault(kind, []).append({"file": n, "w": round(.3 * im.width / im.height, 3), "sw": 3})   # about .3 of the branch width tall
        print(n, im.size, os.path.getsize(os.path.join(o.addon, n)) // 1024, "KB")
vines = []
for kind, seeds in VINES.items():
    for s in seeds:
        im = Image.open(f"masters/hang-fruit-{kind}-s{s}.webp").convert("RGBA"); A = np.array(im); A[..., 3][A[..., 3] < 12] = 0
        im = Image.fromarray(A); im = im.crop(im.getchannel("A").getbbox()); k = 2 * o.tall / im.height
        im = im.resize((max(1, round(im.width * k)), 2 * o.tall), Image.LANCZOS); n = f"{kind}-s{s}.webp"
        im.save(os.path.join(o.addon, n), quality=80, method=6)
        vines.append({"file": n, "w": round(.55 * im.width / im.height, 3), "sw": 2})   # about .55 of the branch width long
        print(n, im.size, os.path.getsize(os.path.join(o.addon, n)) // 1024, "KB")
p = os.path.join(o.addon, "addon.json"); d = json.load(open(p)); d["fruit"] = fruit; d["vines"] = vines; d.setdefault("vineChance", .4); d.setdefault("fruitChance", .5)
json.dump(d, open(p, "w"), indent=1); print(len(fruit), "kinds")
