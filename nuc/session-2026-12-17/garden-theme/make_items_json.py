"""12-17 (Jason: "a JSON ... text file ... easy access", items with "designated orientations and directions"): writes
the first garden/items.json from the pack_spots catalogue + the Japan, night, yard and sign sets. After this the
file is edited by hand (on the NUC: ~/nuc-homelab/web/public/wall/garden/items.json); the page reads it as is.
Also writes "itemfiles" {file: width/height} into index-v2.json so the page knows each picture's shape."""
import json, pathlib, re
from PIL import Image
d = pathlib.Path("deploy/garden")
src = pathlib.Path("pack_spots.py").read_text()
CAT = eval(src[src.index("CAT = {") + 6: src.index("}\n", src.index("CAT = {")) + 1], {"GROW": "sua", "WARM": "su"})
GROUP = re.compile(r"^(plant-|flower-|bush-|pot-)")
# Jason 12-17: where each picture looks right as drawn, read off dir-check.jpg. Something pointing right belongs on
# the LEFT half (it looks into the scene); pointing left -> RIGHT half. Per picture variant ("0", "1") when they differ.
# On the other half the page mirrors it (mirror: true) or skips it (mirror: false, e.g. signs with words).
SIDE = {"adirondack-chair": {"1": "right"}, "bicycle": "left", "kids-bike": {"0": "left", "1": "right"}, "wheelbarrow": "right",
 "mower-push": {"0": "left"}, "deer": "left", "dog-retriever": {"0": "left", "1": "right"}, "person-walking": "right",
 "person-gardener": {"0": "right"}, "flamingo": "right", "rabbit": {"0": "right"}, "squirrel": "right", "watering-can": "right",
 "jp-crane": "right"}
BACK = {"garden-shed-2", "greenhouse", "playground", "plant-arborvitae", "tree-japanese-maple-green", "tree-japanese-maple-red",
        "tree-pussy-willow", "jp-minka", "jp-pagoda", "jp-tea-house", "dead-tree", "fireplace-stone", "fireplace-brick", "dog-house", "compost-bin"}
FRONT = {"kids-ball", "tennis-ball", "pinecones", "acorns", "sticks", "molehill", "gloves-kneeler", "dog-bowl", "dog-toy-rope", "garden-hose", "watering-can"}
NIGHT = {"lantern-iron": .5, "lantern-hurricane": .4, "lantern-moroccan": .7, "lantern-post": 1.6, "lantern-stone-lit": 1.1,
 "lantern-paper-floor": .6, "path-light": .4, "tiki-torch": 1.7, "firepit-stone": .5, "firepit-steel": .6, "firepit-copper": .5,
 "chiminea": 1.3, "fireplace-brick": 2.2, "fireplace-stone": 3.0, "fire-table": .6, "campfire": .6}
YARD = {"statue-frog": .3, "statue-owl": .45, "statue-turtle": .25, "statue-rabbit": .4, "statue-angel": .6, "statue-deer": 1.0,
 "gnome-fishing": .45, "duck-planter": .35, "dog-bowl": .12, "dog-toy-rope": .1, "dog-house": 1.1, "tennis-ball": .07,
 "sticks": .1, "pinecones": .1, "branch-fallen": .35, "molehill": .15, "tree-roots": .3, "stump": .5, "rock-big": 1.0,
 "dead-bush": .9, "dead-tree": 3.0, "leaf-pile": .5, "acorns": .05, "leaf-bag-paper": .9, "leaf-bag-black": .8,
 "rake-leaning": 1.6, "spigot-hose": .7, "mulch-bags": .6, "wheelbarrow-mulch": .75, "bucket-weeds": .4, "gloves-kneeler": .1,
 "trash-can": 1.0, "compost-bin": .9, "sprinkler": .2, "hole-shovel": 1.2, "branch-pile": .7}
SIGN_M = .9
# Jason 12-17: light things tip over in rain or storms (medium ones only in storms); heavy never
LIGHT = {"adirondack-chair", "flamingo", "watering-can", "pot-terracotta-empty", "kids-bike", "leaf-bag-paper", "leaf-bag-black",
         "trash-can", "bucket-weeds", "dog-bowl", "sprinkler", "lantern-paper-floor", "path-light", "tiki-torch", "rake-leaning",
         "garden-tools", "duck-planter", "pot-herbs", "lantern-iron", "lantern-hurricane", "shovel", "soil-bag", "gnome"}
HEAVY = {"garden-shed-2", "greenhouse", "playground", "boulders", "rock-big", "stump", "tree-roots", "molehill", "pond", "fire-pit",
         "firepit-stone", "fireplace-brick", "fireplace-stone", "fire-table", "campfire", "chiminea", "dog-house", "compost-bin",
         "mower-ride-on", "fence-picket", "fence-split-rail", "stone-bridge-2", "lantern-stone-lit", "jp-stone-lantern", "jp-water-basin",
         "jp-minka", "jp-pagoda", "jp-tea-house", "statue-angel", "statue-deer", "statue-frog", "statue-owl", "statue-turtle", "statue-rabbit",
         "snowman", "mulch-bags", "hole-shovel", "branch-pile", "leaf-pile", "sticks", "pinecones", "acorns", "branch-fallen", "dead-tree", "dead-bush"}
ROUND = {"kids-ball", "tennis-ball", "gazing-ball", "dog-toy-rope", "gloves-kneeler"}   # roll or stay, never "tip"
DAY = {"person-gardener", "person-walking", "neighbor-waving", "kids-ball", "kids-bike", "bicycle", "sprinkler", "mower-push",
       "mower-ride-on", "hammock", "patio-set", "garden-hose", "watering-can", "gloves-kneeler", "hole-shovel", "rake-leaning", "playground"}

# 12-17 plant batch 2 (plant2-*): metres, seasons it looks right in (w s u a)
PLANT2 = {"coneflower": (.8, "ua"), "black-eyed-susan": (.7, "ua"), "salvia": (.5, "su"), "daylily": (.7, "su"), "iris": (.7, "s"),
 "tulips": (.4, "s"), "daffodils": (.35, "s"), "fern": (.6, "sua"), "hellebore": (.4, "ws"), "azalea": (.9, "s"), "rhododendron": (1.5, "s"),
 "spirea": (.9, "su"), "holly": (1.4, ""), "juniper": (.6, ""), "yucca": (1.2, ""), "prickly-pear": (1.0, ""), "barrel-cactus": (.5, ""),
 "ocotillo": (2.5, ""), "ca-poppy": (.35, "s"), "sage": (.7, ""), "rosemary": (.8, ""), "tomato-cage": (1.2, "u"), "pepper-plant": (.6, "u"),
 "pumpkins": (.5, "a"), "mums": (.5, "a"), "kale": (.35, "aw"), "winterberry": (1.5, "aw"), "red-dogwood": (1.6, "w"), "zinnias": (.7, "u"),
 "marigolds": (.35, "u"), "foxglove": (1.2, "su"), "hollyhock": (1.8, "u"), "boxwood-ball": (.8, ""), "hydrangea-blue": (1.1, "ua"),
 "peony-white": (.8, "s"), "bleeding-heart": (.7, "s"), "lupine": (.9, "su"), "aster": (.7, "a"), "sedum": (.5, "ua"), "blue-fescue": (.3, "")}
DESERT = {"yucca", "prickly-pear", "barrel-cactus", "ocotillo", "sage", "rosemary", "ca-poppy", "blue-fescue"}
SAYINGS = ["bloom-where-you-are-planted", "grow-with-love", "bees-welcome", "garden-for-all", "dig-in", "home-grown-happiness",
 "beware-of-dog", "please-keep-pets-off-the-lawn", "slow-kids-and-pets-at-play", "smile-you-are-on-camera", "no-trespassing", "video-surveillance"]
items = {}
def add(name, m, seasons="", places="", **k):
    items[name] = {"m": m, "side": SIDE.get(name, "any"), "mirror": not name.startswith("sign-"),
                   "depth": "back" if name in BACK else "front" if name in FRONT else "any",
                   "group": bool(GROUP.match(name)), "max": 1, "seasons": seasons, "time": "day" if name in DAY else "any",
                   "places": places, "themes": "", "lit": False,
                   "weight": "heavy" if name in HEAVY or name in ROUND or name.startswith(("plant-", "tree-", "flower-", "bush-")) or name.startswith("person") or name.startswith("neighbor") else "light" if name in LIGHT else "medium", **k}
for n, (m, se, pl) in CAT.items(): add(n, m, se, pl)
for n, m in NIGHT.items(): add(n, m, time="night", lit=True)
for n, m in YARD.items(): add(n, m, "a" if n in ("leaf-pile", "leaf-bag-paper", "leaf-bag-black", "acorns") else "su" if n in ("sprinkler", "duck-planter") else "sua" if n in ("bucket-weeds", "mulch-bags", "wheelbarrow-mulch", "gloves-kneeler", "hole-shovel") else "")
for n, (m, se) in PLANT2.items():
    add("plant2-" + n, m, se, "south west japan" if n in ("barrel-cactus", "ocotillo", "prickly-pear") else "", group=True, weight="heavy")
for n in SAYINGS: add("sign-" + n, .9, "", "", mirror=False, side="any", depth="any", weight="medium")
# 12-17 kind: which labelled spots it may use (slot_map.py: T tree, H building, B bush, F flowers/small)
for n, it in items.items():
    if n.startswith("tree-") or n in ("dead-tree", "plant-arborvitae", "plant2-ocotillo"): it["kind"] = "tree"
    elif n in ("garden-shed-2", "greenhouse", "playground", "jp-minka", "jp-tea-house", "jp-pagoda", "dog-house", "fireplace-stone"): it["kind"] = "building"
    elif n in ("plant-hydrangea-panicle", "bush-rose-2", "plant-camellia", "plant-boxwood-cone", "plant2-azalea", "plant2-rhododendron", "plant2-spirea",
               "plant2-holly", "plant2-juniper", "plant2-boxwood-ball", "plant2-hydrangea-blue", "plant2-winterberry", "plant2-red-dogwood", "dead-bush"): it["kind"] = "bush"
items["sticks"]["max"] = items["pinecones"]["max"] = items["rock-big"]["max"] = 2
out = {"_how": ["One entry per item (files item/<name>~N.webp). m = metres tall. side = the half of the scene it looks right on",
                "as drawn (left/right/any, or per picture {\"0\": \"left\", \"1\": \"right\"}); on the other half it is mirrored when",
                "mirror is true, else skipped. depth = front/back/any (front = near half). group = may be a drift",
                "of 2-5. max = most per scene. seasons = letters w s u a ('' = all). places = east north south west rockies",
                "alaska british japan ('' = all). time = day/night/any. lit = glows (lanterns, fires). themes = '' for every day,",
                "or a set name (christmas, halloween ...) shown only while that set is on. off = true hides it.",
                "weight = light/medium/heavy: light tips over in rain or storms, medium only in storms, heavy never.",
                "scale = [min, max] size wobble (default [0.85, 1.15]). kind = tree/building/bush/flowers: only on spots labelled for it.",
                "Edit, save, refresh /home. Check: open /home/?g-stress=1 and it must still look tidy."],
       "items": dict(sorted(items.items()))}
for f in sorted(pathlib.Path("signs-out").glob("*.webp")) if pathlib.Path("signs-out").exists() else []:
    pass
json.dump(out, open(d / "items.json", "w"), indent=1)
m = json.load(open(d / "index-v2.json"))
m["itemfiles"] = {f.name: round(Image.open(f).width / Image.open(f).height, 2) for f in sorted((d / "item").glob("*.webp"))}
json.dump(m, open(d / "index-v2.json", "w"), separators=(",", ":"))
print(len(items), "items in items.json;", len(m["itemfiles"]), "files")
