"""make_jobs.py - garden-lifestyle card icons for the Garden theme on /home (2026-12-17).

Jason 12-17: new icons for the garden theme cards, "smart card themed style of a garden lifestyle", outlines in
season colours. One drawing per app (Jason chose this); the season outline and card tint come from CSS, not from
the picture. Each icon = one garden object that stands for the app, on a plain pale background so it reads at 160 px.
Output: garden-icons/<art name>.webp via draw_batch.py in the kitchen container (RealVisXL on imagine).
Run: python make_jobs.py  -> garden-icon-jobs.json
"""
import json

STYLE = ("a single {obj}, centered, small object photographed close up, soft morning garden light, "
         "shallow depth of field, plain pale sage green background, clean, cozy garden lifestyle, high detail")
NEG = ("text, letters, words, watermark, logo, people, person, hands, face, cluttered, busy background, "
       "blurry, lowres, oversaturated, frame, border, multiple objects, cartoon")

ICONS = {  # art name -> garden object standing for the app
    "fitness": "pair of muddy garden boots next to a small kettlebell on a wooden step",
    "library": "stack of old gardening books with a pressed leaf bookmark",
    "garden": "botanical seed catalog open beside seed packets",
    "us": "two clay pots planted together with a heart shaped succulent",
    "reader": "open book resting on a wooden garden bench with a teacup",
    "listen": "vintage radio on a potting bench with trailing ivy",
    "recipes": "wicker basket of fresh vegetables and herbs from the garden",
    "todo": "wooden plant markers in a row stuck in soil",
    "money": "terracotta piggy bank with a small sprout growing from the top",
    "receipts": "seed packets clipped together with a wooden clothespin",
    "warranties": "well kept pruning shears with a paper tag tied on",
    "documents": "wooden garden journal tied with twine",
    "pdf": "pressed flower between two sheets of paper",
    "utilities": "watering can beside a garden hose reel",
    "code": "seedling tray with neat rows of tiny sprouts",
    "containers": "stack of terracotta pots of different sizes",
    "android": "small green robot shaped watering can",
    "engine": "old red wheelbarrow",
    "logs": "cut log rounds stacked with moss on top",
    "home": "small wooden birdhouse on a post",
    "abyss": "deep stone well covered in moss",
    "novashare": "dandelion seed head with seeds blowing away",
    "media": "lantern glowing on a garden path at dusk",
    "automations": "brass garden sprinkler spraying water",
    "notes": "chalkboard garden sign leaning on a flower pot",
    "secrets": "old iron garden gate key on moss",
    "files": "wooden seed drawer cabinet with small labelled drawers",
    "grab": "garden tote bag full of tools",
    "vegas": "potted desert cactus in bloom",
    "capital": "potted apple tree sapling with one red apple",
}

jobs = [{"out": f"garden-icons/{k}.webp", "prompt": STYLE.format(obj=v), "negative": NEG,
         "width": 1024, "height": 1024, "out_max": 320, "seed": 700 + i} for i, (k, v) in enumerate(ICONS.items())]
json.dump(jobs, open("garden-icon-jobs.json", "w"), indent=1)
print(len(jobs), "jobs")
