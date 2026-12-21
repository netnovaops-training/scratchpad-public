"""12-18 Jason: "render a big garden of them as a transparent layer that fills the screen ... then cut out
sections to make rows ... a good set we turn into sprites". LayerDiffuse (RealVisXL) draws wide garden beds of
hydrangeas with their own alpha (no cutting from a background), several seeds and views (bushcut: Jason 'Bushes are fine', no tree-form stalks), saved as RGBA masters.
Run in imagine: python garden_sheet.py  -> /models/garden/garden-<view>-s<seed>.png"""
import os, sys
sys.path.insert(0, "/models/layer"); import ld_core
OUT = "/models/garden"; os.makedirs(OUT, exist_ok=True)
VIEWS = {
 "rowcut": "an isolated cut-out of one long low row of big rounded mophead hydrangea bushes in full bloom, side view at eye level, "
           "many large flower heads, no ground, no lawn, no background, nothing behind the bushes, photorealistic, highly detailed",
 "clumpcut": "an isolated cut-out of three big rounded mophead hydrangea bushes in full bloom growing together side by side, side view, "
             "covered in large flower heads, no ground, no background, photorealistic, highly detailed",
 "bushcut": "an isolated cut-out of one long low dense mounded hedge of big rounded mophead hydrangea bushes, leaves all the way "
            "down to the ground, no visible stems or trunks, packed with many large flower heads, side view at eye level, "
            "no ground, no background, photorealistic, highly detailed",
 "bed": "a wide private garden bed packed full of many big lush mophead hydrangea bushes in rows, side view at eye level, "
        "the whole bed from end to end with the bottom of the bushes visible, soft overcast summer daylight, photorealistic, highly detailed",
 "hedge": "a long low continuous hedge of big rounded mophead hydrangea bushes side by side, seen from the side at eye level from a "
          "short distance, full width, soft overcast summer daylight, photorealistic, highly detailed",
}
p = ld_core.load()
for v, pr in VIEWS.items():
    if len(sys.argv) > 1 and v not in sys.argv[1:]: continue
    for s in ((5, 8, 19, 33, 52, 66, 71, 88) if v == "bushcut" else (3, 14, 27, 41)):
        f = f"{OUT}/garden-{v}-s{s}.png"
        if os.path.exists(f): continue
        ld_core.draw(p, pr, s, w=1536, h=640, steps=32).save(f); print("ok", f, flush=True)
