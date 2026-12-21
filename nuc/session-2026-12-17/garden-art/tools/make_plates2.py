"""Background plates v2 (Jason 12-17): every scene redrawn straight-lens with NO beds baked in (beds/flowers/trees are
add-on sprites on top). Key words first: SDXL's CLIP reads ~77 tokens, the rest is cut (12-17 neat-bed lesson).
Regions: east NY (+ Adirondack hills), north Chicago, south Phoenix desert, west California (+ coastal cliffs),
rockies (new: Denver/Boise/Edmonton). Pools for everyone: alaska (Anchorage). Casey only (off until access): british.
Plus add-on sprites: bed rows per region and British items."""
import json
LENS = "photo, 50mm lens at eye level, straight level horizon, one-point perspective"
FG = "open empty lawn in the foreground"
PLACE = {
 "east": "a New York backyard edged with leafy maples and oaks, gentle Adirondack hills far behind",
 "north": "a Midwest backyard near Chicago with tall oaks and a flat prairie horizon",
 "south": "an Arizona desert yard with gravel, saguaro and palo verde, red rocky mountains far behind",
 "west": "a California backyard with olive trees and golden rolling hills, ocean cliffs far behind",
 "rockies": "a Colorado mountain yard with pines and aspens, snowy Rocky Mountain peaks far behind",
 "alaska": "an Anchorage backyard with spruce and birch, huge snowy Chugach mountains far behind",
 "british": "an English cottage garden lawn with clipped hedges, a stone wall and a thatched cottage far behind",
}
FGX = {"south": "open empty gravel yard in the foreground"}
SEASON = {
 "spring": {"east": "spring, fresh green leaves", "north": "spring, fresh green leaves", "south": "spring, desert wildflowers far off",
            "west": "spring, green hills", "rockies": "spring, snow on the peaks only", "alaska": "late spring, snow on the peaks only", "british": "spring, fresh green"},
 "summer": {"_": "summer, full green leaves", "south": "summer, hot dry", "west": "summer, golden dry hills"},
 "autumn": {"_": "autumn, orange red and yellow leaves", "south": "autumn, dry", "west": "autumn, golden hills",
            "rockies": "autumn, golden aspens", "alaska": "autumn, yellow birches, first snow on peaks"},
 "winter": {"_": "winter, bare trees and snow on the ground", "south": "winter, cool clear desert", "west": "winter, green hills after rain",
            "british": "winter, frost on the lawn, bare hedges"},
}
TIME = {"morning": "soft clear morning sky, gentle early light", "day": "bright blue sky with small white clouds",
        "evening": "golden sunset sky", "night": "dark blue night sky with moonlight", "wet": "grey rainy overcast sky, wet ground"}
NEG = ("fisheye, wide-angle distortion, panorama, curved horizon, tilted horizon, doorbell camera, low angle, "
       "garden beds, raised beds, flower beds, people, cars, text, watermark, cartoon, illustration, painting, blurry, lowres")
jobs = []
for r in PLACE:
    for s in SEASON:
        sea = SEASON[s].get(r) or SEASON[s]["_"]
        for t in TIME:
            for k in range(2):
                jobs.append({"out": f"plates2/{r}-{s}-{t}~{k}.webp",
                             "prompt": f"{LENS}, {PLACE[r]}, {sea}, {TIME[t]}, {FGX.get(r, FG)}, natural light, realistic",
                             "negative": NEG, "width": 1344, "height": 768, "out_max": 1600, "seed": 31000 + 53 * k})
WHITE = "isolated on pure white background, single object small and centered, long shot, photo of "
ADD = {
 "beds-neat-veg": "three identical cedar raised vegetable beds in a straight neat row, front view",
 "beds-neat-flower": "two neat rectangular cedar raised beds full of tulips and daffodils, front view",
 "beds-desert": "a neat low stone-edged bed of agave, cactus and golden barrel succulents",
 "beds-coastal": "a neat low bed of lavender, rosemary and salvia with a stone edge",
 "beds-rockies": "a neat rock garden bed with columbine, blue flax and small pines",
 "beds-cottage": "an English cottage border of foxgloves, roses, hollyhocks and delphiniums",
 "brit-phone-box": "a red British telephone box", "brit-post-box": "a red British pillar post box",
 "brit-tea-set": "a china tea set with teapot, cups and scones on a small garden table",
 "brit-robin": "a European robin bird with a red breast", "brit-wellies": "a pair of green wellington boots",
 "brit-bunting": "a string of Union Jack bunting flags", "brit-wheelbarrow": "an old wooden garden wheelbarrow",
 "brit-hedgehog": "a small hedgehog", "brit-bench": "a weathered teak memorial garden bench",
 "brit-sundial": "a stone garden sundial on a pedestal", "brit-cloche": "a glass bell cloche over a seedling",
 "brit-allotment-shed": "a small green wooden allotment shed", "brit-corgi": "a corgi dog standing",
 "brit-topiary": "a clipped yew topiary in a stone urn", "brit-watering-can": "a green metal Haws watering can",
}
for n, d in ADD.items():
    for k in range(2):
        jobs.append({"out": f"addons/{n}~{k}.webp", "prompt": WHITE + d,
                     "negative": "scenery, landscape, background, grass field, sky, horizon, cropped, cut off, text, watermark, cartoon, illustration",
                     "width": 1024, "height": 1024, "out_max": 1024, "seed": 57000 + 89 * k})
json.dump(jobs, open("plates2-jobs.json", "w"), indent=1)
print(len(jobs)); print(jobs[0]["prompt"]); print(len(jobs[0]["prompt"].split()))
