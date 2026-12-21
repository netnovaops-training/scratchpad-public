"""make_jobs.py - critter sprites for the Garden theme on /home (2026-12-17).

Jason 12-17: "add stars and fireflys and other fun things ... ants and critters during the day and night both fun and
bad that animate". Each critter is drawn as a macro photo on plain white, then cut out with rembg (CPU) into a
transparent WebP the page animates. Two seeds each; the better cut is picked by eye. Stars stay CSS (no drawing).
kind: good / bad (bad ones show on cards with a problem). when: day / night / both.
Run: python make_jobs.py -> critter-jobs.json (draw_batch.py in the kitchen container, RealVisXL on imagine).
"""
import json

CRITTERS = [  # name, what to draw, kind, when
    ("ant", "black garden ant walking, side view", "good", "day"),
    ("honeybee", "honeybee flying with wings spread, top view", "good", "day"),
    ("ladybug", "red ladybug with black spots, top view", "good", "day"),
    ("monarch", "monarch butterfly with wings open, top view", "good", "day"),
    ("dragonfly", "blue dragonfly with wings spread, top view", "good", "day"),
    ("hummingbird", "ruby throated hummingbird hovering, side view", "good", "day"),
    ("earthworm", "pink earthworm curled in an S shape", "good", "day"),
    ("firefly", "firefly beetle with glowing yellow green tail, side view", "good", "night"),
    ("luna-moth", "pale green luna moth with wings open, top view", "good", "night"),
    ("cricket", "brown field cricket, side view", "good", "night"),
    ("tree-frog", "small green tree frog sitting, side view", "good", "night"),
    ("aphid", "cluster of three small green aphids", "bad", "day"),
    ("slug", "brown garden slug crawling, side view", "bad", "both"),
    ("snail", "garden snail with brown shell crawling, side view", "bad", "both"),
    ("japanese-beetle", "metallic green japanese beetle, top view", "bad", "day"),
    ("mosquito", "mosquito with long legs, side view", "bad", "night"),
    ("wasp", "yellow jacket wasp, side view", "bad", "day"),
    ("caterpillar", "green tomato hornworm caterpillar, side view", "bad", "day"),
]
STYLE = ("macro photograph of a single {what}, whole body in frame, centered, isolated on a pure white background, "
         "sharp focus, natural colors, high detail")
NEG = ("text, watermark, logo, people, hands, plants, leaves, flowers, ground, shadow, multiple animals, cartoon, "
       "illustration, blurry, lowres, frame, border, background clutter")

jobs = []
for i, (name, what, kind, when) in enumerate(CRITTERS):
    for k in (0, 1):
        jobs.append({"out": f"critters/{name}~{k}.webp", "prompt": STYLE.format(what=what), "negative": NEG,
                     "width": 1024, "height": 1024, "out_max": 512, "seed": 1100 + i * 10 + k})
json.dump(jobs, open("critter-jobs.json", "w"), indent=1)
json.dump([{"name": n, "kind": k, "when": w} for n, _, k, w in CRITTERS], open("critters.json", "w"), indent=1)
print(len(jobs), "jobs")
