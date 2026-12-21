"""12-19 Jason: "Christmas bulbs ... can have a variety all over everything". Trim each xmas-* master (ball + hook
string) to its alpha box, drop specks, shrink to TALL px, save WebP q80 into the hang add-on and list them under
addon.json xmas.files as {file, w, sw}; w is a share of the branch width (size varies +-15% at run time).
  py make_ornaments.py ADDON_DIR [--tall 150]"""
import glob, json, os, argparse
import numpy as np
from PIL import Image
a = argparse.ArgumentParser(); a.add_argument("addon"); a.add_argument("--tall", type=int, default=150); o = a.parse_args()
files = []
for f in sorted(glob.glob("masters/xmas-*.webp")):
    im = Image.open(f).convert("RGBA"); A = np.array(im)
    A[..., 3][A[..., 3] < 10] = 0                      # faint specks out
    im = Image.fromarray(A); im = im.crop(im.getchannel("A").getbbox())
    s = o.tall / im.height; im = im.resize((max(1, round(im.width * s)), o.tall), Image.LANCZOS)
    n = os.path.basename(f); im.save(os.path.join(o.addon, n), quality=80, method=6)
    files.append({"file": n, "w": .045, "sw": 5})
    print(n, im.size, os.path.getsize(os.path.join(o.addon, n)) // 1024, "KB")
p = os.path.join(o.addon, "addon.json"); d = json.load(open(p)); d["xmas"]["files"] = files
json.dump(d, open(p, "w"), indent=1); print(len(files), "ornaments")
