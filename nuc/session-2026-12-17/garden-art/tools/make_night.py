"""Night set (Jason 12-17: "lanterns and fire pits and fireplaces ... of different varieties ... more dramatic so
they're easier to draw and filter"). Bold single objects, hard edges, lit, on pure white so the cut-out is clean;
the page adds the glow at night with CSS (a halo on white can't be cut out)."""
import json
WHITE = ("isolated on pure white background, single object centered, full object in frame, studio product photo, "
         "bold strong silhouette, high contrast, dramatic warm light, photo of ")
NEG = ("scenery, landscape, background, grass, sky, horizon, smoke cloud, cropped, cut off, several objects, text, "
       "watermark, cartoon, illustration, blurry")
ADD = {
 "lantern-iron": "a black wrought iron garden lantern with a lit candle glowing inside",
 "lantern-hurricane": "a copper hurricane lantern with a bright flame",
 "lantern-moroccan": "a brass Moroccan floor lantern with glowing patterned cut-outs",
 "lantern-post": "a tall wooden garden post lantern with a glowing amber glass top",
 "lantern-stone-lit": "a stone garden lantern with warm candlelight glowing from its window",
 "lantern-paper-floor": "a white paper floor lantern glowing warm on the ground",
 "path-light": "a black solar garden path light glowing",
 "tiki-torch": "a bamboo tiki torch with a bright orange flame",
 "firepit-stone": "a round stone ring fire pit with big orange flames and logs",
 "firepit-steel": "a black steel fire bowl on legs with bright flames",
 "firepit-copper": "a hammered copper fire bowl with flames",
 "chiminea": "a terracotta clay chiminea with a glowing fire inside",
 "fireplace-brick": "a freestanding outdoor brick fireplace with a roaring fire",
 "fireplace-stone": "a tall outdoor stone fireplace with chimney and a fire burning",
 "fire-table": "a square concrete gas fire table with a row of flames",
 "campfire": "a small campfire of crossed logs with tall flames on a ring of rocks",
}
jobs = [{"out": f"night/{n}~{k}.webp", "prompt": WHITE + d, "negative": NEG, "width": 1024, "height": 1024,
         "out_max": 1024, "seed": 61000 + 97 * k} for n, d in ADD.items() for k in range(3)]
json.dump(jobs, open("night-jobs.json", "w"), indent=1); print(len(jobs))
