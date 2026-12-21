"""12-19 Jason: "I want all of these to hang on the foreground images ... enough of those to vary ... Christmas bulbs to
hang down from those". Foreground carrier branches (no fruit of their own; the add-on hangs items from their lower
edge) + glass ornaments for Dec 1 - Jan 6. LayerDiffuse transparent + detail pass, same recipe as the library.
Re-runnable: skips files that exist. Output /models/layer/out/{carrier,xmas}-*.webp"""
import os, ld_core
PHOTO = "photorealistic, natural soft daylight, highly detailed, sharp focus"
ISO = "one single isolated object with empty space all around it, nothing touching the edges"
NEG = ld_core.NEG + ", bee, bees, insect, insects, fruit, flowers, text"
CARRY = {"oak": "a long leafy oak tree branch with lobed green oak leaves", "pine": "a long white pine tree branch with soft needle clusters",
         "maple": "a long leafy maple tree branch with green maple leaves", "dogwood": "a long dogwood tree branch with green oval leaves",
         "magnolia": "a long southern magnolia branch with big glossy dark green leaves", "holly": "a long american holly branch with spiky glossy leaves",
         "catalpa": "a long catalpa tree branch with big heart-shaped leaves", "locust": "a long honey locust branch with fine feathery leaflets"}
XMAS = {"red": "shiny red", "gold": "shiny gold", "silver": "shiny silver", "green": "shiny deep green", "blue": "shiny blue", "frosted": "frosted white"}
OUT = "/models/layer/out"; p = ld_core.load()
jobs = [(f"carrier-{k}-s{s}", f"{v}, hanging down and reaching sideways into view from above, seen from slightly below, a tree branch overhanging the foreground, {ISO}, {PHOTO}", 1344, 768, s)
        for k, v in CARRY.items() for s in (11, 23, 37)]
jobs += [(f"xmas-{k}-s{s}", f"a single {v} glass christmas ornament ball with a small metal cap and a thin wire hook on top, hanging, {ISO}, {PHOTO}", 1024, 1024, s)
         for k, v in XMAS.items() for s in (11, 23)]
for name, pr, w, h, s in jobs:
    if os.path.exists(f"{OUT}/{name}.webp"): continue
    im = ld_core.draw(p, pr, s, w=w, h=h, neg=NEG); im = ld_core.detail(p, im, pr, s, neg=NEG)
    im.save(f"{OUT}/{name}.webp", lossless=True); print(name, flush=True)
print("done")
