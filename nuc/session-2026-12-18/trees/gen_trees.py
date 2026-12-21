# 12-18 Jason: new lake trees as sprites (the keyed-out old trees keep an edge). Runs INSIDE the imagine container
# (RealVisXL v5, local GPU): docker cp gen_trees.py imagine:/tmp/ && docker exec imagine python /tmp/gen_trees.py
# Key: plain white + whitekey.py --all-white (12-17 garden sprites); magenta was ignored (drew sky+water). Plate = empty lake, no trees across it.
import json, urllib.request, os
OUT = "/tmp/trees"; os.makedirs(OUT, exist_ok=True)
KEY = ("isolated on pure white background, single subject centered, full subject in frame, studio photo, "
       "sharp natural leaf edges, soft daylight, photorealistic")   # 12-18: white like the 12-17 garden sprites (SDXL ignores a magenta backdrop)
NEG = "cartoon, drawing, painting, blurry, text, watermark, frame, ground, grass, sky, clouds, water, lake, reflection, horizon, landscape, people, gradient background"
LONG = "isolated on pure white background, single object small and centered, long shot, photo of "
JOBS2 = [
  ("treeline2", 1536, 640, LONG + "a wide clump of several summer deciduous trees and bushes side by side, oak and willow, full green crowns, whole trunks visible, studio photo, photorealistic"),
  ("oak2", 1024, 1024, LONG + "a single broad summer oak tree, whole tree from trunk base to crown top in frame, photorealistic"),
  ("willow2", 1024, 1024, LONG + "a single weeping willow tree in summer, whole tree from trunk base to crown top in frame, photorealistic"),
  ("bush2", 1152, 768, LONG + "a low rounded group of green summer shrubs, whole shrubs in frame, photorealistic"),
]
JOBS = JOBS2 if True else [
  ("treeline", 1536, 640, "a long dense row of lush summer deciduous trees and bushes, oak ash and willow, full rounded green crowns of different heights, " + KEY),
  ("oak", 1024, 1024, "a single broad mature summer oak tree, wide full rounded green crown, " + KEY),
  ("willow", 1024, 1024, "a single weeping willow tree in summer, long hanging green branches, " + KEY),
  ("ash", 896, 1152, "a single tall summer ash tree, airy layered green crown, " + KEY),
  ("bush", 1152, 768, "a low cluster of dense green summer shrubs and young trees, " + KEY),
  ("overhang", 1152, 896, "large overhanging oak branches with dense summer leaves reaching in from the top left, seen from below, " + KEY),
  ("plate", 1536, 896, "photo of a calm ivy pond lake at golden hour, open sky, far shore is a low flat reed meadow with NO trees, still reflective water, white water lilies and ivy pads in the foreground, gravel path on the left edge, photorealistic, 8k"),
]
for name, w, h, p in JOBS:
    for seed in (11, 23, 37, 51):
        f = f"{OUT}/{name}-s{seed}.png"
        if os.path.exists(f): continue
        body = json.dumps({"prompt": p, "negative": NEG if name != "plate" else "trees, forest, cartoon, text, watermark, people", "seed": seed, "width": w, "height": h}).encode()
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8020/draw", body, {"Content-Type": "application/json"}), timeout=900)
        open(f, "wb").write(r.read()); print("done", f, flush=True)
urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8020/release", b"{}", {"Content-Type": "application/json"}), timeout=60)
print("all done")
