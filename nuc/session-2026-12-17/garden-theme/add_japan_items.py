"""12-17: adds the checked Japan cut-outs (garden-art/jp-cut, BiRefNet) to the v2 Garden.
Kept after a look at check/jp-cut.jpg; left out: bamboo fence (a texture), bridges and koi (need water),
stepping stones and torii (cut failed or a pattern), pagoda~1 (cropped), paper lanterns (hang, no ground), beds-japan~1.
Also copies them into garden-art/library so pack_spots.py picks them up next time."""
import json, pathlib, shutil
from PIL import Image
ART = pathlib.Path("D:/scratchpad/nuc/session-2026-12-17/garden-art"); d = pathlib.Path("deploy/garden")
KEEP = {"jp-bonsai": .6, "jp-crane": 1.4, "jp-deer-scarer": .9, "jp-maple-pot": .8, "jp-minka": 5.0, "jp-pagoda": 9.0,
        "jp-tea-house": 4.0, "jp-stone-lantern": 1.2, "jp-water-basin": .5, "jp-cat": .35}
SKIP = {"jp-pagoda~1"}
m = json.load(open(d / "index-v2.json"))
m["items"] = [r for r in m["items"] if not r[0].startswith("item/jp-")]
for f in sorted((ART / "jp-cut").glob("jp-*.webp")):
    base = f.stem.split("~")[0]
    if base not in KEEP or f.stem in SKIP: continue
    shutil.copy2(f, d / "item" / f.name); shutil.copy2(f, ART / "library" / f.name)
    im = Image.open(f); m["items"].append(["item/" + f.name, KEEP[base], "", "japan", round(im.width / im.height, 2)])
shutil.copy2(ART / "jp-cut/beds-japan~0.webp", d / "addon/bed-japan.webp")
if "bed-japan" not in m["addon"]: m["addon"].append("bed-japan")
json.dump(m, open(d / "index-v2.json", "w"), separators=(",", ":"))
print(len(m["items"]), "items;", sum(r[3] == "japan" for r in m["items"]), "japan-only")
