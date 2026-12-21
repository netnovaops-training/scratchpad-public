"""Scene library build (12-18, reusable for any scene/project): masters (LayerDiffuse RGBA webp) -> trimmed web copies
+ library.json (all items, with hinge data) + approved.json (what the engine may pick; Jason edits it).
Per item: crop to the subject (+2% pad), web copy max 512 px tall (q78, alpha kept), ar = w/h, anchor ax/ay = base
point (centre of the solid alpha in the lowest 4% of rows), trunk-top pivot for trees (narrowest solid run in the
lower third), crown attach for parts. Items with a .FAIL marker are listed but never approved.
Usage: library_build.py <masters dir> <out dir>"""
import re
import sys, os, json, glob
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
items = {i["id"]: i for i in json.load(open(os.path.join(src, "items.json")))}
lib, ok = [], []
for f in sorted(glob.glob(os.path.join(src, "*.webp"))):
    stem = os.path.basename(f)[:-5]; iid, seed = stem.rsplit("-s", 1)
    it = items.get(iid)
    if not it: continue
    im = Image.open(f).convert("RGBA"); a = np.asarray(im)[..., 3]
    if it["kind"] == "water":                                  # 12-18: LayerDiffuse often draws the reflection too; the engine
        rows = (a > 128).sum(1); yy = np.nonzero(rows)[0]        # makes its own, so cut just below the widest (floating pads) row
        if len(yy):
            lo = int(yy.min() + (yy.max() - yy.min()) * .3); r = lo + int(np.argmax(rows[lo:yy.max() + 1]))
            cut = min(im.height, r + int((yy.max() - yy.min()) * .03) + 2)
            ar = np.asarray(im).copy(); ar[cut:, :, 3] = 0; im = Image.fromarray(ar); a = ar[..., 3]
    ys, xs = np.nonzero(a > 25)
    if not len(ys): continue
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    pw, ph = int((x1 - x0) * .02) + 2, int((y1 - y0) * .02) + 2
    box = (max(0, x0 - pw), max(0, y0 - ph), min(im.width, x1 + pw), min(im.height, y1 + ph))
    c = im.crop(box); ca = np.asarray(c)[..., 3] > 128
    h, w = ca.shape
    rows = ca[int(h * .96):]                                   # base: centre of the solid pixels in the lowest 4%
    bx = np.nonzero(rows.any(0))[0]
    ax = float(bx.mean() / w) if len(bx) else .5
    ay = float((np.nonzero(ca.any(1))[0].max() + 1) / h)
    hinge = {}
    if it["kind"] == "tree":                                   # trunk top: narrowest solid run in the lower half -> where the crown starts
        widths = [(r, ca[r].sum()) for r in range(int(h * .5), int(h * .95))]
        if widths:
            r = min(widths, key=lambda t: t[1])[0]; hinge["trunk_top"] = [round(ax, 3), round(r / h, 3)]
    t = c.copy(); t.thumbnail((512 * 4, 512)) if c.height >= c.width else t.thumbnail((512, 512 * 4))
    name = f"{stem}.webp"; t.save(os.path.join(out, name), quality=78, method=6)
    fl = None
    if "hydrangea" in it["species"]:                          # 12-18: bloom pixels (not leaf-green) on their own layer -> the engine hue-shifts only the flowers
        hsv = np.asarray(t.convert("RGB").convert("HSV")).astype(float); ta = np.asarray(t)[..., 3]
        hue = hsv[..., 0] * 360 / 255; sat = hsv[..., 1] / 255; val = hsv[..., 2] / 255
        leaf = (hue > 55) & (hue < 170) & (sat > .18)
        m = (ta > 0) & ~leaf & ((sat > .1) | (val > .7))
        fa = np.asarray(t).copy(); fa[..., 3] = np.where(m, fa[..., 3], 0)
        fl = f"{stem}-fl.webp"; Image.fromarray(fa).save(os.path.join(out, fl), quality=78, method=6)
    fail = os.path.exists(os.path.join(src, stem + ".FAIL"))
    rec = {"file": name, "id": iid, "seed": int(seed), "kind": it["kind"], "part": it["part"], "species": it["species"],
           "season": it["season"], "ar": round(w / h, 4), "ax": round(ax, 3), "ay": round(ay, 3), **hinge,
           "kb": round(os.path.getsize(os.path.join(out, name)) / 1024, 1), "checked_ok": not fail, **({"fl": fl} if fl else {})}
    lib.append(rec)
    if not fail and it["part"] in ("whole", "addon") and it["kind"] != "hang": ok.append({k: rec[k] for k in ("file", "kind", "species", "season", "ar", "ax", "ay", "fl") if k in rec})
json.dump(lib, open(os.path.join(out, "library.json"), "w"), indent=1)
# 12-18: scene sets (ids scene-<scene>-...) also get approved-<scene>.json, so a scene picks only plants that fit it
gen = [r for r, l in zip(ok, [x for x in lib if x["checked_ok"] and x["part"] in ("whole", "addon") and x["kind"] != "hang"]) if not l["id"].startswith("scene-")]
json.dump(gen, open(os.path.join(out, "approved.json"), "w"), indent=1)
for sc in sorted({re.match(r"scene-(.+?)-(grass|ground|tree|shrub|rock|water|base|skin)-", l["id"]).group(1) for l in lib if l["id"].startswith("scene-")}):
    pick = [r for r, l in zip(ok, [x for x in lib if x["checked_ok"] and x["part"] in ("whole", "addon") and x["kind"] != "hang"]) if l["id"].startswith(f"scene-{sc}-")]
    json.dump(pick, open(os.path.join(out, f"approved-{sc}.json"), "w"), indent=1)
kb = sum(r["kb"] for r in lib)
print(f"{len(lib)} items, {len(ok)} approved (pending Jason's check), web total {kb / 1024:.1f} MB, max {max(r['kb'] for r in lib):.0f} KB")
