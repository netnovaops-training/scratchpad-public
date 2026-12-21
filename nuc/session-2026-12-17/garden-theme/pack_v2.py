"""Garden backgrounds v2 (12-17): the straight-lens plates (seed ~1, picked by eye: more open ground, clearer horizon
in all 7 places) become garden/scene/<place>-<season>-<mood>.webp, 1600 px wide, WebP q60 (same as v1).
Places: east north south west rockies (regions) + alaska (rotates in for everyone) + british (Casey, pin-only for now)."""
import json, pathlib, time
from PIL import Image
ART = pathlib.Path("D:/scratchpad/nuc/session-2026-12-17/garden-art/out/plates2")
dest = pathlib.Path("deploy/garden"); sc = dest / "scene"
old = sc.with_name("scene-v1"); 
if not old.exists(): sc.rename(old)
sc.mkdir(exist_ok=True)
names = []
for f in sorted(ART.glob("*~1.webp")):
    n = f.stem[:-2]
    src = f if f.exists() else ART / (n + "~0.webp")
    im = Image.open(src).convert("RGB"); im.thumbnail((1600, 1600))
    im.save(sc / (n + ".webp"), "WEBP", quality=60, method=6); names.append(n)
m = json.load(open(dest / "index.json")); m["scene"] = names; m["v"] = time.strftime("%Y%m%d%H%M")
json.dump(m, open(dest / "index.json", "w"), separators=(",", ":"))
print(len(names), "scenes;", round(sum(p.stat().st_size for p in sc.iterdir()) / 1048576, 1), "MB")
