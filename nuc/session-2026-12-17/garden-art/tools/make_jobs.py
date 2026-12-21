"""Write all-jobs.json: 15 skies, tree/border sprites (cut out later), 6 Christmas headers, 320 card flowers."""
import json
NEG = "cartoon, illustration, painting, drawing, text, watermark, logo, people, person, buildings, power lines, blurry, lowres, oversaturated"
SKYNEG = NEG + ", trees, ground, horizon, land, birds"
CUTNEG = NEG + ", house, fence, sky, clouds, landscape, roots, exposed roots, pot, close-up"
skies = {
 "dawn": "pale pink and lavender dawn sky, thin high clouds lit from below",
 "morning-clear": "clear mid-spring morning sky, soft blue gradient, a few small white cumulus clouds, golden light from the left",
 "midday-clear": "bright clear midday sky, deep blue at the top fading lighter, scattered fair-weather cumulus",
 "partly-cloudy": "partly cloudy afternoon sky, large white cumulus clouds with blue gaps",
 "high-cirrus": "breezy sky with long wispy cirrus streaks across pale blue",
 "golden-hour": "warm golden hour sky, peach and amber clouds, low sun glow on the right",
 "sunset": "vivid sunset sky, orange and rose clouds, deep blue above",
 "dusk": "calm dusk sky, deep indigo fading to soft orange at the bottom, first star",
 "night-clear": "clear night sky, dark navy, many faint stars, soft moonlight glow",
 "overcast": "soft grey overcast sky, layered stratus clouds, diffuse even light",
 "light-rain": "light spring rain sky, grey clouds with soft rain streaks, a lighter patch breaking through",
 "storm": "dramatic thunderstorm sky, dark towering clouds, distant lightning",
 "fog": "misty foggy morning sky, pale white-grey haze, faint sun disk",
 "snow": "winter snowfall sky, pale grey clouds, soft falling snowflakes",
 "after-rain": "sky clearing after rain, broken clouds, faint rainbow, fresh light",
}
jobs = [{"out": f"sky/{k}.webp", "prompt": f"wide panoramic photo of a {v}, only sky, high detail, natural colors",
         "negative": SKYNEG, "width": 1536, "height": 640, "out_max": 1600, "seed": 100 + i} for i, (k, v) in enumerate(skies.items())]
trees = {
 "dogwood-bloom": "a flowering white dogwood tree in spring bloom",
 "redbud-bloom": "a flowering eastern redbud tree covered in pink-purple blossom",
 "maple-spring": "a red maple tree with a broad round crown of fresh red and green spring leaves",
 "maple-summer": "a sugar maple tree with a full dense green summer crown",
 "maple-autumn": "a sugar maple tree with brilliant orange and red autumn leaves",
 "birch": "a white birch tree with light green leaves",
 "crabapple-bloom": "a flowering crabapple tree covered in pink blossom",
 "pine-snow": "a spruce tree dusted with fresh snow",
 "bare-winter": "a bare deciduous tree in winter, fine branch silhouette",
 "palo-verde": "a palo verde desert tree with yellow blossom and green trunk",
 "mesquite": "a velvet mesquite desert tree with a wide airy crown",
 "palm": "a tall slender california fan palm tree",
 "jacaranda": "a jacaranda tree in full purple bloom",
 "olive": "a silvery olive tree with a rounded crown",
}
for i, (k, v) in enumerate(trees.items()):
    jobs.append({"out": f"sprite/tree-{k}.webp", "prompt": f"photo of a single full mature {v}, full tree from trunk base to crown, trunk standing in a small patch of lawn, seen from 20 meters away, isolated on a plain pure white background, studio cutout",
                 "negative": CUTNEG, "width": 768, "height": 1024, "out_max": 900, "seed": 200 + i})
beds = {
 "spring-tulips": "small red and yellow tulips and daffodils",
 "summer-perennials": "purple coneflowers, black-eyed susans and lavender",
 "autumn-mums": "orange and bronze chrysanthemums with a few small pumpkins",
 "winter-evergreen": "low snow-dusted evergreen shrubs and red winterberry",
 "desert-succulents": "agave, golden barrel cactus and orange desert marigold on gravel",
 "coastal-mediterranean": "lavender, salvia and orange california poppies",
}
for i, (k, v) in enumerate(beds.items()):
    jobs.append({"out": f"sprite/bed-{k}.webp", "prompt": f"photo of a long low garden flower bed of {v}, on a strip of green lawn, seen from 10 meters away, wide side view, isolated on a plain pure white background, studio cutout",
                 "negative": CUTNEG, "width": 1536, "height": 512, "out_max": 1600, "seed": 300 + i})
xmas = [
 "snowy home garden at dusk, evergreen trees with warm string lights, a wreath on a garden gate, soft falling snow",
 "snow-covered backyard at night, a decorated spruce tree glowing with colored lights, lantern on a garden path",
 "frosty winter garden morning, red cardinal on a holly bush, snow on evergreen shrubs, pale sun",
 "garden shed decorated for christmas with a wreath and garland, snowy raised beds, warm window glow",
 "winter garden path lined with glowing lanterns and small lit evergreens, gentle snowfall at twilight",
 "christmas poinsettias and amaryllis on a snowy garden potting bench, evergreen boughs, soft daylight",
]
for i, v in enumerate(xmas):
    jobs.append({"out": f"xmas/xmas-{i+1}.webp", "prompt": f"wide panoramic photo of a {v}, cozy, natural colors, high detail",
                 "negative": NEG, "width": 1536, "height": 640, "out_max": 1600, "seed": 400 + i})
F = json.load(open("flowers.json"))
place = {"east": "New York", "north": "Chicago", "south": "Phoenix", "west": "Los Angeles"}
n = 0
for region, city in place.items():
    for season, names in F[region].items():
        for name in names:
            slug = name.lower().replace(" ", "-").replace("'", "")
            jobs.append({"out": f"flower/{region}-{season}-{slug}.webp",
                         "prompt": f"soft light airy close-up photo of {name} in a home garden near {city} in {season}, pale high-key light, gentle pastel tones, shallow depth of field, lots of soft bright negative space",
                         "negative": NEG + ", dark, moody, black background", "width": 1024, "height": 1024, "out_max": 640, "seed": 1000 + n})
            n += 1
json.dump(jobs, open("all-jobs.json", "w"), indent=1)
print(len(jobs), "jobs;", n, "flowers")
