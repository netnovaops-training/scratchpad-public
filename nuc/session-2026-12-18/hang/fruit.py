"""12-19 Jason: "include things like apple, oranges, and papayas, and just random fruit" + small berries, nuts and
little fruits that hang from a tree (rendered, not drawn in code: "they don't look good"; no blueberries: bush).
Same recipe as honeycomb.py (LayerDiffuse transparent + detail pass). Re-runnable: skips files already made.
Output /models/layer/out/hang-fruit-<slug>-s<seed>.webp; picked by eye from a contact sheet."""
import os, ld_core
from check_sprite import check
NEG = ld_core.NEG + ", bee, insect, hand, basket, plate, table, cut fruit, sliced"
PHOTO = "photorealistic, natural soft daylight, highly detailed, sharp focus"
ISO = "one single isolated object with empty space all around it, nothing touching the edges"
ITEMS = {   # slug: what hangs
    "oranges": "two ripe oranges with a few glossy leaves", "papayas": "a cluster of three ripe yellow-orange papayas",
    "lemons": "two ripe yellow lemons with leaves", "peaches": "two ripe peaches with leaves", "figs": "three ripe purple figs",
    "pomegranate": "one ripe red pomegranate with leaves", "mangoes": "two ripe red-yellow mangoes on long stems",
    "green-apples": "two green apples with leaves", "plums": "a small cluster of ripe purple plums",
    "cherries": "a pair of ripe red cherries on long stems",   # 12-19 Jason: grapes = vine, berries = bushes (currant, elder out)
    "rowan": "a cluster of bright orange-red rowan berries",
    "hawthorn": "a cluster of small red hawthorn berries", "mulberries": "a few ripe dark mulberries",
    "hazelnuts": "two hazelnuts in green leafy husks", "walnuts": "two green walnuts in their husks",
    "chestnut": "a spiky green chestnut burr", "beechnuts": "small open beechnut husks",
    "avocados": "two ripe dark green avocados on long stems", "dragon-fruit": "one bright pink dragon fruit with green-tipped scales",
    "star-fruit": "two ripe yellow star fruit (carambola)",
    "red-apples": "two ripe shiny red apples with leaves", "grapefruits": "two ripe pink-yellow grapefruits with glossy leaves",   # 12-19 Jason 3rd pass
    "vine-ivy": "a long trailing strand of green ivy vine with leaves", "vine-wild": "a long trailing wild vine tendril with small leaves and curls",   # 12-19 Jason: "Avocados, mangos, dragon fruit, star fruit"
}
p = ld_core.load()
for slug, what in ITEMS.items():
    for seed in (11, 23):
        n = f"/models/layer/out/hang-fruit-{slug}-s{seed}"
        if os.path.exists(n + ".webp"): continue
        PR = f"{what} hanging from a short twig, {ISO}, {PHOTO}"
        im = ld_core.draw(p, PR, seed, w=896, h=1152, neg=NEG); r = check(im, "rock")
        im = ld_core.detail(p, im, PR, seed, neg=NEG)   # hanging items touch the top by design; judged by eye
        im.save(n + ".webp", lossless=True); print(slug, seed, r.get("ok"), flush=True)
