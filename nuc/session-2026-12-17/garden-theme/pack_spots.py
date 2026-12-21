"""12-17 grounding (Jason: items "have a hard time determining where ... the ground" is): packs Japan into the v2
scenes, copies the checked cut-outs to garden/item/, and writes into index-v2.json:
  "spots": {scene: {"g": lawn line, "p": [[x, y, s], ...]}}   (tools/ground_spots.py, all 0..1 of the picture)
  "items": [[file, metres tall, seasons ("" = all; else letters w s u a), places ("" = all)], ...]
garden.js puts the bed and 3-5 items on those spots, base on the ground, height = metres x s x 0.31 x picture height
(1 m at the bottom edge of a 50 mm eye-level frame is ~31% of it), far ones first."""
import json, pathlib, shutil, subprocess, time
from PIL import Image
ART = pathlib.Path("D:/scratchpad/nuc/session-2026-12-17/garden-art")
dest = pathlib.Path("deploy/garden"); sc = dest / "scene2"
for f in sorted((ART / "out/japan-plates").glob("*~1.webp")):
    im = Image.open(f).convert("RGB"); im.thumbnail((1600, 1600)); im.save(sc / (f.stem[:-2] + ".webp"), "WEBP", quality=60, method=6)
subprocess.run([r"C:/Users/USER/.venvs/cardart/Scripts/python.exe", str(ART / "tools/ground_spots.py"), str(sc),
                str(ART / "spots-v2.json"), str(ART / "check/spots-v2.jpg")], check=True)
SP = json.load(open(ART / "spots-v2.json"))
# metres, seasons (w=winter s=spring u=summer a=autumn; "" all), places ("" all)
GROW, WARM = "sua", "su"
CAT = {"adirondack-chair": (1.0, "", ""), "bicycle": (1.0, "", ""), "birdbath": (.9, "", ""), "birdhouse": (1.8, "", ""),
 "boulders": (.8, "", ""), "bush-rose-2": (1.0, WARM, "east north west british"), "cat": (.3, "", ""), "deer": (1.3, "", "east north rockies alaska"),
 "dog-retriever": (.6, "", ""), "dog-small": (.35, "", ""), "fence-picket": (1.0, "", "east north"), "fence-split-rail": (1.1, "", "rockies north alaska"),
 "fire-pit": (.5, "", ""), "flamingo": (.8, GROW, "east south"), "flower-peony": (.6, WARM, ""), "flower-rose": (.7, WARM, ""),
 "flower-sunflower": (1.8, "u", "north east rockies"), "garden-bench-2": (.9, "", ""), "garden-hose": (.3, GROW, ""),
 "garden-shed-2": (2.6, "", "east north west rockies british"), "garden-tools": (1.2, GROW, ""), "gazing-ball": (.9, "", ""), "gnome": (.4, "", ""),
 "greenhouse": (2.6, "", "east north west british"), "hammock": (1.2, WARM, "east west south"), "kids-ball": (.25, WARM, ""), "kids-bike": (.7, GROW, ""),
 "ladder-planter": (1.2, GROW, ""), "mower-push": (1.0, GROW, "east north west rockies"), "mower-ride-on": (1.1, GROW, "east north"),
 "park-bench": (.9, "", ""), "patio-set": (1.0, GROW, ""), "person-gardener": (1.7, GROW, ""), "person-walking": (1.7, "", ""),
 "neighbor-waving": (1.7, "", ""), "plant-agave": (.8, "", "south west"), "plant-arborvitae": (2.2, "", "east north"),
 "plant-boxwood-cone": (1.0, "", ""), "plant-camellia": (1.2, "s", "west british"), "plant-heuchera": (.4, GROW, ""), "plant-hosta": (.5, WARM, "east north"),
 "plant-hydrangea-panicle": (1.3, "ua", "east north west"), "plant-lavender": (.6, WARM, "west british"), "plant-ornamental-grass": (1.0, "", ""),
 "plant-trailing-petunia": (.5, WARM, ""), "playground": (2.5, "", "east north west"), "pond": (.4, GROW, ""), "pot-geranium": (.5, WARM, ""),
 "pot-glazed-blue": (.5, "", ""), "pot-herbs": (.4, GROW, ""), "pot-terracotta-empty": (.4, "", ""), "rabbit": (.25, GROW, ""), "shovel": (1.2, "", ""),
 "snowman": (1.5, "w", "east north rockies alaska"), "soil-bag": (.4, "s", ""), "squirrel": (.2, "", ""),
 "tree-japanese-maple-green": (3.0, WARM, "west east japan"), "tree-japanese-maple-red": (3.0, "a", "west east japan"), "tree-pussy-willow": (3.0, "s", "east north"),
 "watering-can": (.35, GROW, ""), "jp-bonsai": (.6, "", "japan"), "jp-crane": (1.4, "", "japan"), "jp-deer-scarer": (.9, "", "japan"), "jp-maple-pot": (.8, "", "japan"), "jp-minka": (5.0, "", "japan"), "jp-pagoda": (9.0, "", "japan"), "jp-tea-house": (4.0, "", "japan"), "jp-stone-lantern": (1.2, "", "japan"), "jp-water-basin": (.5, "", "japan"), "jp-cat": (.35, "", ""), "wheelbarrow": (.7, GROW, "")}
items, it = [], dest / "item"; it.mkdir(exist_ok=True)
for f in sorted((ART / "library").glob("*.webp")):
    base = f.stem.split("~")[0]
    if base in CAT:
        shutil.copy2(f, it / f.name); m, se, pl = CAT[base]; items.append(["item/" + f.name, m, se, pl, round(Image.open(f).width / Image.open(f).height, 2)])
m = json.load(open(dest / "index-v2.json"))
m["scene"] = sorted(p.stem for p in sc.glob("*.webp")); m["spots"] = {k: {"g": v["g"], "p": v["spots"]} for k, v in SP.items()}
m["items"] = items; m["v"] = time.strftime("%Y%m%d%H%M")
json.dump(m, open(dest / "index-v2.json", "w"), separators=(",", ":"))
print(len(m["scene"]), "scenes,", len(items), "items,", round((dest / "index-v2.json").stat().st_size / 1024), "KB manifest")
