"""sky_masks.py - 12-17: sky + far-band masks from the saved Depth Anything maps (depth/<scene>-depth.png, near=bright).
Column scan from the top: sky = the unbroken run of very far pixels from the top edge down (so the sky's reflection in a
pond, below the tree line, is NOT sky); far = the next unbroken run of far-ish pixels (hills, mountains, far tree line):
clouds / sky colour may sit in front of it, never in front of anything nearer.
First try (flood fill in sky_assets.py) found 0 sky: PIL floodfill on an Image made by fromarray did not change it.
Writes depth/<scene>-sky.png, -far.png (white + alpha), sky-stats.json and depth-sheet.png (blue = sky, orange = far)."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
D, SRC = Path("depth"), Path("../out")
stats, rows = {}, []
for f in sorted(D.glob("*-depth.png")):
    name = f.name[:-10]; n = np.asarray(Image.open(f), np.float32) / 255
    img = Image.open(SRC / f"{name}-summer.webp").convert("RGB"); c = np.asarray(img, np.float32)
    lum = c.mean(2); mx, mn = c.max(2), c.min(2); sat = (mx - mn) / (mx + 1)
    L = Image.fromarray(lum.astype(np.uint8))      # smooth = low local contrast (sky), trees are busy
    busy = np.asarray(L.filter(ImageFilter.MaxFilter(7)), np.float32) - np.asarray(L.filter(ImageFilter.MinFilter(7)), np.float32)
    skyish = ((c[..., 2] >= c[..., 0] - 6) | ((lum > 165) & (sat < .22))) & (busy < 28) & (lum > 80)
    cand = (n < 0.06) & skyish
    col = np.cumprod(cand, axis=0).astype(bool)          # first pass: straight down from the top edge
    bottoms = np.where(col.any(0), col.shape[0] - np.argmax(col[::-1], 0), 0)
    hb = int(np.percentile(bottoms[bottoms > 0], 90) + .03 * n.shape[0]) if (bottoms > 0).any() else 0
    # v3 (12-17 night check: sky beside a tree trunk, under the canopy's sides, was missed by the column scan and
    # stayed lit as a box): flood-fill the candidates connected to the top edge, but only above the horizon row hb, so a
    # pond's sky reflection further down never counts. (PIL floodfill needs a copy() of a fromarray image.)
    m = Image.fromarray((cand & (np.arange(n.shape[0])[:, None] < hb)).astype(np.uint8) * 255).copy()
    for x in np.flatnonzero(col[0])[::8]:
        if m.getpixel((int(x), 0)) == 255: ImageDraw.floodfill(m, (int(x), 0), 128)
    sky = np.asarray(m) == 128
    sky &= np.asarray(Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))) > 0   # drop 1-2 px slivers
    far = np.cumprod((n < 0.12) | sky, axis=0).astype(bool) & ~sky
    top = np.where(sky.any(0), sky.shape[0] - np.argmax(sky[::-1], 0), 0)       # first non-sky row per column
    far &= np.arange(n.shape[0])[:, None] < (top + 0.15 * n.shape[0])[None, :]   # thin band just under the sky
    far &= sky.any(0)[None, :]
    far &= (c[..., 2] >= c[..., 0] - 10) & (sat < .35) & (busy < 40)   # hazy blue-grey = distant hills / mountains only
    for nm, mk in (("sky", sky), ("far", far)):
        a = Image.fromarray((mk * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
        o = Image.new("RGBA", a.size, (255, 255, 255, 0)); o.putalpha(a); o.save(D / f"{name}-{nm}.png", optimize=True)
    cols = sky.any(0).mean()
    stats[name] = {"sky": round(float(sky.mean()), 3), "far": round(float(far.mean()), 3), "sky_cols": round(float(cols), 3),
                   "sky_bottom": round(float(np.where(sky.any(1))[0].max() / n.shape[0]), 3) if sky.any() else 0}
    ov = c.copy()
    ov[sky] = ov[sky] * .4 + np.array([60, 140, 255]) * .6; ov[far] = ov[far] * .4 + np.array([255, 150, 40]) * .6
    rows.append(Image.fromarray(ov.astype(np.uint8)).resize((384, 208)))
    print(name, stats[name])
(D / "sky-stats.json").write_text(json.dumps(stats, indent=1))
sheet = Image.new("RGB", (384 * 4, 208 * ((len(rows) + 3) // 4)))
for i, r in enumerate(rows): sheet.paste(r, (384 * (i % 4), 208 * (i // 4)))
sheet.save(D / "depth-sheet.png"); print("Outcome:", len(rows), "scenes")
