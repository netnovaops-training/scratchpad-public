"""12-17: add width/height to each item in index-v2.json (for the no-overlap check) and drop the bridges (need water)."""
import json, pathlib
from PIL import Image
d = pathlib.Path("deploy/garden"); m = json.load(open(d / "index-v2.json"))
out = []
for row in m["items"]:
    f = row[0]
    if "bridge" in f: continue
    im = Image.open(d / f); out.append(row[:4] + [round(im.width / im.height, 2)])
m["items"] = out; json.dump(m, open(d / "index-v2.json", "w"), separators=(",", ":")); print(len(out), "items")
