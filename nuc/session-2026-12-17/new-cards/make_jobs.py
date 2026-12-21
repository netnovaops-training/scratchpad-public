"""make_jobs.py - pictures for the 17 new /home cards, both themes (2026-12-17).

Jason 12-17: "Make music, cloud, office, watch, studio(no), tor, torrent, peewee, help ... /kitchen, /game, /find,
/reviews, /portfolio, /learning", plus Mom's and Casey's pages "needs icons for both themes", and Gallery.
Deep Space: the 12-08 cadet style (gen_icons STYLE/NEG), calm only (a missing mood falls back to calm in home.js).
Garden: the garden-icons style (one garden-life object per app; season ring is CSS).
Output: space/<name>.webp and garden/<name>.webp via draw_batch.py in the kitchen container.
"""
import json
import sys

sys.path.insert(0, "D:/scratchpad/nuc/session-2026-12-08/icons")
from gen_icons import NEG, STYLE  # noqa: E402

sys.path.insert(0, "D:/scratchpad/nuc/session-2026-12-17/garden-icons")
GSTYLE = ("a single {obj}, centered, small object photographed close up, soft morning garden light, "
          "shallow depth of field, plain pale sage green background, clean, cozy garden lifestyle, high detail")
GNEG = ("text, letters, words, watermark, logo, people, person, hands, face, cluttered, busy background, "
        "blurry, lowres, oversaturated, frame, border, multiple objects, cartoon")

CARDS = {  # art name: (space object, garden object)
    "music": ("a glowing vinyl record with a pair of headphones", "vintage gramophone on a garden table with roses"),
    "cloud": ("a glowing cloud made of light hovering over a server", "fluffy white cloud shaped topiary bush"),
    "office": ("a sleek desk lamp over an open document folder", "wooden writing desk in a greenhouse with paper and pen"),
    "watch": ("a lighthouse beacon sweeping light", "brass pocket watch hanging on a garden trellis"),
    "tor": ("an onion made of glowing purple glass", "red onion bulb with green sprouts on soil"),
    "torrent": ("a glowing waterfall of light pouring into a crystal", "small garden waterfall fountain pouring into a stone basin"),
    "help": ("a lifebuoy ring glowing orange", "red and white life ring hanging on a garden fence"),
    "kitchen": ("a copper cooking pot with steam", "copper pot on a rustic garden kitchen counter with herbs"),
    "game": ("a cute glowing sprout in a game controller shaped pot", "tiny sprout in a pot shaped like a game controller"),
    "find": ("a magnifying glass over a star map", "brass magnifying glass over a leaf"),
    "reviews": ("a checklist clipboard with glowing check marks", "clipboard with a seed planting checklist on a potting bench"),
    "portfolio": ("a leather portfolio case with glowing pages", "leather portfolio folder with pressed flowers"),
    "learning": ("a stack of books with a glowing graduation cap", "school slate and books under an apple tree"),
    "mom": ("a cozy armchair with a knitted blanket and a teacup", "wicker rocking chair on a porch with a teacup and a quilt"),
    "casey": ("a nurse's stethoscope shaped like a heart beside a military dog tag", "stethoscope coiled beside a pot of lavender"),
    "peewee": ("a vintage radio microphone glowing warm", "vintage microphone on a garden table with a single red rose"),
    "gallery": ("a picture frame showing a nebula", "wooden easel with a painted garden canvas"),
}

jobs = []
for i, (name, (sp, ga)) in enumerate(CARDS.items()):
    jobs.append({"out": f"newcards/space/{name}.webp", "prompt": STYLE.format(obj=sp), "negative": NEG,
                 "width": 1024, "height": 1024, "out_max": 160, "seed": 2100 + i})
    jobs.append({"out": f"newcards/garden/{name}.webp", "prompt": GSTYLE.format(obj=ga), "negative": GNEG,
                 "width": 1024, "height": 1024, "out_max": 320, "seed": 2200 + i})
json.dump(jobs, open("D:/scratchpad/nuc/session-2026-12-17/new-cards/jobs.json", "w"), indent=1)
print(len(jobs), "jobs")
