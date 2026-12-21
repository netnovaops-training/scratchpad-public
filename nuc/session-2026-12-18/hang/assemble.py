"""12-19 hang add-on settings + item sprites. ITEMS: species -> its one item kind (file in masters/, width as a fraction
of the branch width). Fruit branches (apple, pear, ...) carry their own painted fruit, so they get no items.
Rewrites addon.json keeping the "carriers" that make_carrier.py added. Item sprites: trim to alpha, 200 px tall, q80."""
import json, os
from PIL import Image
AD = "../beta2/app/addons/hang"
ITEMS = {"oak": [("hang-cluster-of-acorns-on-an-oak-twig-s23", .05)], "pine": [("hang-two-pine-cones-hanging-from-a-pine-twig-s23", .11)],
         "catalpa": [("hang-long-catalpa-bean-pods-hanging-s23", .045)], "locust": [("hang-honey-locust-pods-hanging-s23", .045)],
         "magnolia": [("hang-southern-magnolia-seed-pod-s11", .05)], "dogwood": [("hang-red-dogwood-berries-on-a-twig-s23", .05)],
         "holly": [("hang-american-holly-berries-on-a-sprig-s11", .09)], "maple": [("hang-cluster-of-maple-seed-samaras-s23", .06)]}
def web(n, tall=200):
    out = f"{AD}/{n}.webp"
    if not os.path.exists(out):
        im = Image.open(f"masters/{n}.webp").convert("RGBA"); im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())
        im = im.resize((round(im.width * tall / im.height), tall), Image.LANCZOS); im.save(out, quality=80, method=6)
    return n + ".webp"
cf = f"{AD}/addon.json"; old = json.load(open(cf)) if os.path.exists(cf) else {}
cfg = {"note": "12-19 show = branches per load (different species); slots = top-edge spots (x centre, w width, of stage); "
               "items = each species' one kind (w = fraction of branch width); fill = share of tips that get an item; "
               "xmas = Dec 1 - Jan 6 ornaments of any colour on every tip (?xmas=1 / 0 to force)",
       "show": 3, "fill": .6,
       "slots": [{"x": .12, "w": .26}, {"x": .32, "w": .24}, {"x": .5, "w": .22}, {"x": .68, "w": .24}, {"x": .88, "w": .26}],
       "items": {k: [{"file": web(n), "w": w} for n, w in v] for k, v in ITEMS.items()},
       "xmas": old.get("xmas", {"from": "12-01", "to": "01-06", "files": []}),
       "carriers": old.get("carriers", [])}
json.dump(cfg, open(cf, "w"), indent=1); print(len(cfg["items"]), "kinds,", len(cfg["carriers"]), "carriers,", len(cfg["xmas"]["files"]), "ornaments")
