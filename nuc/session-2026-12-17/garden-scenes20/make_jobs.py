"""Build the job list for the 20 full garden scenes (pre-rendered backdrops, sprites become accents only).

Output: jobs.json for garden-art/draw_batch.py (imagine service, RealVisXL v5, 30 steps).
Each scene x 4 looks (summer, autumn, winter, night) = 80 pictures, 1536x864 (16:9).
Same seed per scene across looks so the layout stays close; same camera wording everywhere so
every scene has the same eye-level perspective and a calm sky in the top third for the cards.
Time of day (dawn/dusk) is done later in CSS over the summer/autumn/winter picture; night has
its own picture because CSS cannot switch lanterns on.
Prompts: camera words FIRST because imagine cuts at 500 chars and CLIP reads ~77 tokens.
Outcome: not yet run (2026-12-17).
"""
import json, pathlib

CAMERA = ("wide eye-level photo, flowers close in foreground corners, low horizon line, big open sky in the upper third, "
          "off-centre, deep depth, realistic")
NEG = ("cartoon, illustration, painting, drawing, 3d render, text, watermark, logo, signature, people, person, "
       "animals, cars, power lines, blurry, lowres, oversaturated, symmetrical, centered, fisheye, frame, border")

SCENES = [
    ("cottage", "an English cottage garden, curving old brick path, tall foxgloves, climbing roses, white picket fence close in the foreground, thatched cottage in the distance"),
    ("wisteria-wall", "an old dry-stone wall covered in wisteria, an open wooden gate, an orchard of fruit trees beyond the wall"),
    ("glasshouse", "inside a tall Victorian glasshouse, ferns and palms, hanging fern baskets, iron and glass roof above, wet stone floor"),
    ("conservatory", "inside a grand conservatory, a small glass orchid case with orchids inside it, tropical plants all around, glass roof"),
    ("japanese", "a Japanese garden, red maple tree, koi pond, stone lantern, moss and raked gravel, a wooden arched bridge in the distance"),
    ("kitchen-garden", "a walled kitchen garden, raised vegetable beds, espaliered pear trees trained on an old red brick wall, a potting shed"),
    ("meadow", "a wildflower meadow from low down, poppies and daisies close in the foreground, a single big oak tree on the far horizon"),
    ("rose-arbour", "a long rose arbour tunnel leading the eye to a stone bench and a small fountain, lawn edges"),
    ("mediterranean", "a Mediterranean terrace, terracotta pots, lemon trees, pink bougainvillea on a white wall, the blue sea far below"),
    ("desert", "a desert garden, agave and saguaro cactus, gravel paths, flat stones, red mesas on the horizon"),
    ("woodland", "a woodland shade garden, hostas and ferns, white birch trunks, light filtering through the leaves"),
    ("stone-steps", "flower beds cascading down old stone steps beside a small rocky stream"),
    ("lavender", "rows of lavender running toward a stone farmhouse, cypress trees"),
    ("tropical", "a tropical courtyard, banana leaves, a hibiscus hedge, a mosaic tile fountain, terracotta floor"),
    ("allotment", "a community allotment garden, bean trellises, a row of sunflowers, small wooden sheds, a scarecrow"),
    ("parterre", "a formal parterre garden, clipped box hedge knots, topiary cones, gravel walks, a stately house far off"),
    ("rooftop", "a rooftop garden, wooden planters with grasses and flowers, string lights, a city skyline behind"),
    ("orchard", "an apple orchard, old apple trees, a wooden ladder against a tree, a low stone wall"),
    ("winter-garden", "a formal garden with clipped yew hedges, holly with red berries, a small glasshouse"),
    ("ivy-pond", "a ivy pond with white water lilies, white flowers along the banks, a gravel path with lanterns"),
]

LOOKS = {
    "summer": "in high summer, lush and full of flowers, bright soft daylight",
    "autumn": "in autumn, orange and red leaves, fallen leaves on the ground, soft golden daylight",
    "winter": "in winter, light snow on everything, bare branches, red berries, soft grey daylight",
    "night": "at night, moonlight, warm glowing lanterns and lights, deep blue sky with stars",
}

jobs = []
for n, (key, desc) in enumerate(SCENES):
    for look, words in LOOKS.items():
        jobs.append({"out": f"scenes20/{key}-{look}.webp",
                     "prompt": f"{CAMERA}, {desc}, {words}",
                     "negative": NEG, "width": 1536, "height": 864, "out_max": 1920,
                     "seed": 31000 + n})
pathlib.Path(__file__).with_name("jobs.json").write_text(json.dumps(jobs, indent=1))
print(len(jobs), "jobs")
