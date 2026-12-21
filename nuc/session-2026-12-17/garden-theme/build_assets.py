"""Build wall/garden/ for the Garden theme from the drawn art and Robin's photos (2026-12-17).
in:  garden-art/out/{sky,sprite,xmas,flower}  (sprite = drawn on white; cut here with rembg in docker)
     robin-photos/out/*.webp + index.json         (people and trip landscapes left out)
out: <dest>/garden/{sky,sprite,xmas,flower,robin}/ + index.json  (what garden.js reads)
"""
import json, pathlib, shutil, subprocess, sys, time
S = pathlib.Path("D:/scratchpad/nuc/session-2026-12-17")
ART, ROBIN = S / "garden-art/out", S / "robin-photos/out"
dest = pathlib.Path(sys.argv[1]) / "garden"
for d in ("sky", "sprite", "xmas", "flower", "robin"): (dest / d).mkdir(parents=True, exist_ok=True)
def copy(kind):
    names = []
    for f in sorted((ART / kind).glob("*.webp")):
        shutil.copy2(f, dest / kind / f.name); names.append(f.stem)
    return names
man = {"v": time.strftime("%Y%m%d%H%M"), "mode": "scene", "sky": copy("sky"), "xmas": copy("xmas")}
# pre-rendered scenes (Jason 12-17: compress after): 1600 px wide, WebP q60, no metadata
from PIL import Image
(dest / "scene").mkdir(exist_ok=True); man["scene"] = []
for f in sorted((ART / "scenes").glob("*.webp")) if (ART / "scenes").exists() else []:
    im = Image.open(f).convert("RGB"); im.thumbnail((1600, 1600))
    im.save(dest / "scene" / f.name, "WEBP", quality=60, method=6); man["scene"].append(f.stem)
# sprites: the cut-out picked per sprite by garden-art/tools/pick_sprites.py (white key or rembg, gemma4-graded)
cut = S / "garden-art/sprites-picked"
man["tree"], man["bed"] = [], []
for f in sorted(cut.glob("*.webp")):
    shutil.copy2(f, dest / "sprite" / f.name)
    k, name = f.stem.split("-", 1)
    man["tree" if k == "tree" else "bed"].append(name)
man["flower"] = {}
for f in sorted((ART / "flower").glob("*.webp")):
    region, season, _ = f.stem.split("-", 2)
    shutil.copy2(f, dest / "flower" / f.name)
    man["flower"].setdefault(region, {}).setdefault(season, []).append(f.name)
SEAS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring", 6: "summer", 7: "summer", 8: "summer",
        9: "autumn", 10: "autumn", 11: "autumn"}
idx = json.load(open(ROBIN / "index.json"))
man["robin"] = []
for k, v in sorted(idx.items()):
    if v.get("people") or v.get("kind") not in ("flower", "plant", "garden", "garden-item", "dog"): continue
    t = v.get("taken") or ""
    shutil.copy2(ROBIN / f"{k}.webp", dest / "robin" / f"{k}.webp")
    man["robin"].append({"f": f"{k}.webp", "s": SEAS.get(int(t[5:7]), "") if t[5:7].isdigit() else ""})
json.dump(man, open(dest / "index.json", "w"), separators=(",", ":"))
tot = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())
print({k: (len(v) if isinstance(v, list) else sum(len(x) for r in v.values() for x in r.values())) for k, v in man.items() if k != "v"}, tot // 1024, "KB")
