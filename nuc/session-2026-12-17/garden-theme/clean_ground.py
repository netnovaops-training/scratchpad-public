"""12-17 (Jason: "people and dogs have some white under them"): BiRefNet kept the soft grey-white floor shadow of the
studio photo. Removes it: in the bottom part of the picture, pale low-colour pixels joined to the outside (flood
fill from the transparent border) become transparent; then the picture is cropped to what is left.
White subjects (white dog, statues) only get the bottom 6% cleaned, so their own fur or paint stays.
Usage: clean_ground.py ITEM_DIR  (writes in place; originals kept in ITEM_DIR/_before-clean/)"""
import sys, pathlib, shutil
import numpy as np
from PIL import Image
d = pathlib.Path(sys.argv[1]); keep = d / "_before-clean"; keep.mkdir(exist_ok=True)
WHO = ("person-", "neighbor-", "dog-", "deer", "flamingo", "cat~", "rabbit", "squirrel", "jp-crane", "gnome")   # jp-cat: nibbled its base, left as is
WHITE = ("dog-small", "jp-cat", "jp-crane", "statue-angel")
n = 0
for f in sorted(d.glob("*.webp")):
    if not f.name.startswith(WHO): continue
    im = Image.open(f).convert("RGBA"); a = np.asarray(im).copy(); H, W = a.shape[:2]
    rgb = a[..., :3].astype(int); mx, mn = rgb.max(2), rgb.min(2)
    white = f.name.startswith(WHITE)
    pale = (mn > (150 if white else 112)) & ((mx - mn) < (28 if white else 34))   # grey-white, almost no colour (darker shadow ok for coloured subjects)
    top = int(H * (.94 if f.name.startswith(WHITE) else .7))
    zone = np.zeros((H, W), bool); zone[top:] = True
    # 12-17 v2 (flood fill ate white trousers and bellies): per column, only pale pixels BELOW the lowest coloured
    # (not pale) pixel go, so shadows on the floor leave and anything above the feet stays
    solid = (a[..., 3] > 0) & ~pale
    seen = np.zeros((H, W), bool)
    for x in range(W):
        col = np.where(solid[:, x])[0]; low = col.max() + 1 if col.size else 0
        low = max(low, top)
        seen[low:, x] = pale[low:, x] & (a[low:, x, 3] > 0)
    k = int(seen.sum())
    if k < 40: continue
    shutil.copy2(f, keep / f.name); a[seen, 3] = 0
    out = Image.fromarray(a); out = out.crop(out.getbbox()); out.save(f, "WEBP", quality=85); n += 1
    print(f.name, k, "px removed")
print(n, "cleaned")
