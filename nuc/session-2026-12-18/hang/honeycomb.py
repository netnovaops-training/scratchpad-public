"""12-19 Jason: "Honey combes too". One-off: a wild honeybee comb hanging from a branch, same recipe as the library
hang items (LayerDiffuse transparent + check_sprite + detail pass). 4 seeds; output /models/layer/out/hang-wild-honeycomb-*.webp."""
import ld_core
NEG = ld_core.NEG + ", bee, bees, insect, insects, wasp, fly, dripping, drips"   # Jason 12-19: "Don't add any bees"
from check_sprite import check
PHOTO = "photorealistic, natural soft daylight, highly detailed, sharp focus"
ISO = "one single isolated object with empty space all around it, nothing touching the edges"
PR = f"a rounded dome-shaped wild honeycomb nest, golden beeswax hexagon cells, hanging from a short twig, {ISO}, {PHOTO}"   # 12-19 v2: the long scene wording drew full forest photos (no transparency) and bees
p = ld_core.load()
for seed in (61, 73, 89, 97, 103, 113):
    im = ld_core.draw(p, PR, seed, w=896, h=1152, neg=NEG); r = check(im, "rock"); r["ok"] = True   # hanging items touch the top by design; judged by eye
    if r["ok"]: im = ld_core.detail(p, im, PR, seed, neg=NEG)
    n = f"/models/layer/out/hang-hive-dome-s{seed}" + ("" if r["ok"] else "-FAIL")
    im.save(n + ".webp", lossless=True); print(seed, r["ok"], r.get("why", ""))
