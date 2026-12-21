# 12-18 Jason: one-time North American plant LIBRARY for every living scene (trees whole + parts, shrubs, ground
# plants). Runs INSIDE the imagine container (RealVisXL v5, local GPU). Per item and seed:
#   1) text2img on white ("isolated on pure white background ... long shot")  2) white -> key colour (orange; blue
#   for autumn colour)  3) img2img at 0.32 so leaf edges blend into the key colour. Writes /tmp/treelib/<id>-s<seed>.png
#   + items.json (id, kind, species, part, season, key). Keying runs on the PC: orangekey.py (KEY=...).
# Re-runnable: skips images already made. Usage: python tree_lib.py [seeds...]   (default 11 23)
import sys, os, json, torch, numpy as np
from PIL import Image, ImageFilter
from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline
OUT = "/tmp/treelib"; os.makedirs(OUT, exist_ok=True)
SEEDS = [int(s) for s in sys.argv[1:]] or [11, 23]
TREES = ["northern red oak", "white oak", "sugar maple", "red maple", "paper birch", "weeping willow",
         "eastern white pine", "colorado blue spruce", "american sycamore", "flowering dogwood", "southern magnolia",
         "bald cypress", "tulip poplar", "eastern redbud", "quaking aspen", "eastern red cedar", "eastern hemlock",
         "american holly", "sweetgum", "american elm"]
EVERGREEN = {"eastern white pine", "colorado blue spruce", "southern magnolia", "eastern red cedar", "eastern hemlock", "american holly"}
SHRUBS = ["boxwood shrub", "bigleaf hydrangea shrub in bloom", "azalea shrub in bloom", "mountain laurel shrub",
          "creeping juniper shrub", "american elderberry shrub", "staghorn sumac shrub", "arrowwood viburnum shrub"]
GROUND = ["clump of cattails", "clump of goldenrod in bloom", "common milkweed plants", "clump of switchgrass",
          "clump of little bluestem grass", "ostrich fern clump", "queen annes lace flowers", "black-eyed susan flower clump",
          "patch of white clover", "pickerelweed in bloom", "tussock sedge clump", "three pine cones on the ground",
          "small pile of fallen oak leaves"]
LONG = "isolated on pure white background, single object small and centered, long shot, photo of "
items = []
def add(id_, kind, species, part, season, prompt, w=1024, h=1024, key="orange"):
    items.append(dict(id=id_, kind=kind, species=species, part=part, season=season, key=key, prompt=prompt, w=w, h=h))
for t in TREES:
    s = t.replace(" ", "-")
    add(f"tree-{s}-whole-summer", "tree", t, "whole", "summer", LONG + f"a single {t} tree in summer, whole tree from trunk base to crown top in frame, photorealistic")
    add(f"tree-{s}-crown-summer", "tree", t, "crown", "summer", LONG + f"the leafy crown of a {t} tree in summer, only the canopy of leaves, no trunk, photorealistic")
    add(f"tree-{s}-trunk", "tree", t, "trunk", "any", LONG + f"the bare trunk of a {t} tree with root flare and the first thick limbs, bark texture, no leaves, photorealistic", 768, 1152)
    add(f"tree-{s}-limb-summer", "tree", t, "limb", "summer", LONG + f"a single leafy branch of a {t} tree in summer, photorealistic", 1152, 768)
    if t not in EVERGREEN:
        add(f"tree-{s}-whole-autumn", "tree", t, "whole", "autumn", LONG + f"a single {t} tree in autumn with fall colour leaves, whole tree from trunk base to crown top in frame, photorealistic", key="blue")
for sh in SHRUBS:
    add("shrub-" + sh.replace(" ", "-"), "shrub", sh, "whole", "summer", LONG + f"a {sh}, whole plant in frame, photorealistic", 1152, 896)
for g in GROUND:
    add("ground-" + g.replace(" ", "-").replace("'", ""), "ground", g, "whole", "summer", LONG + f"{g}, whole plant in frame, photorealistic", 1152, 896)
# batch 2 (12-18 Jason): things that hang off trees (fruit, cones, pods, blossoms), overhanging fruit branches,
# rocks from pebbles to boulders, grass patches and single tufts (each sways on its own)
HANG = ["cluster of acorns on an oak twig", "two pine cones hanging from a pine twig", "cluster of maple seed samaras",
        "sweetgum seed balls hanging on a twig", "southern magnolia seed pod", "long catalpa bean pods hanging",
        "honey locust pods hanging", "red apples hanging on a branch", "crabapples hanging on a twig",
        "ripe persimmons hanging on a branch", "pawpaw fruit hanging", "pecans in husks on a twig", "wild grape cluster on a vine",
        "american holly berries on a sprig", "red dogwood berries on a twig", "pink eastern redbud blossoms on a twig",
        "white flowering dogwood blossoms on a branch", "white southern magnolia flower on a branch"]
for hg in HANG:
    add("hang-" + hg.replace(" ", "-"), "hang", hg, "addon", "any", LONG + f"{hg}, close up, photorealistic", 1024, 1024)
for fr in ("apple", "persimmon", "crabapple", "pear"):
    add(f"overhang-{fr}", "overhang", fr, "limb", "autumn", LONG + f"a long leafy {fr} tree branch heavy with hanging ripe fruit, reaching sideways, photorealistic", 1344, 768)
ROCKS = ["small pile of smooth river pebbles", "three smooth grey river stones", "a medium mossy granite rock",
         "a large weathered granite boulder", "a large mossy boulder with lichen", "a flat limestone slab rock",
         "a low pile of fieldstones", "a single round grey stone"]
for rk in ROCKS:
    add("rock-" + rk.replace(" ", "-"), "rock", rk, "whole", "any", LONG + f"{rk}, photorealistic", 1152, 896, key="blue")
GRASS = ["a patch of green lawn grass", "a single tuft of tall wild grass", "a clump of tall meadow grass with seed heads",
         "a tuft of fine fescue grass", "a clump of dry golden autumn grass", "a patch of clover and grass"]
for gr in GRASS:
    add("grass-" + gr.replace(" ", "-"), "grass", gr, "whole", "summer" if "autumn" not in gr else "autumn",
        LONG + f"{gr}, whole clump with its base, photorealistic", 1152, 896, key="blue" if "autumn" in gr or "golden" in gr else "orange")
json.dump(items, open(f"{OUT}/items.json", "w"), indent=1)
NEG = "cartoon, drawing, painting, blurry, text, watermark, frame, sky, clouds, horizon, landscape, field, water, people, gradient background"
KEYC = {"orange": (255, 120, 0), "blue": (0, 70, 255)}
WORD = {"orange": "bright orange", "blue": "bright blue"}
t2i = StableDiffusionXLPipeline.from_pretrained("/models/realvisxl-v5", torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
i2i = StableDiffusionXLImg2ImgPipeline.from_pipe(t2i)
t2i.enable_vae_slicing()
todo = [(it, s) for it in items for s in SEEDS if not os.path.exists(f"{OUT}/{it['id']}-s{s}.png")]
print(len(items), "items,", len(todo), "images to make", flush=True)
for n, (it, s) in enumerate(todo, 1):
    g = torch.Generator("cuda").manual_seed(s)
    white = t2i(prompt=it["prompt"], negative_prompt=NEG, width=it["w"], height=it["h"], num_inference_steps=30, guidance_scale=5.0, generator=g).images[0]
    a = np.asarray(white).astype(np.int16); mn, mx = a.min(2), a.max(2)
    m = Image.fromarray((((mn > 200) & (mx - mn < 30)) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.5))
    init = Image.composite(Image.new("RGB", white.size, KEYC[it["key"]]), white, m)
    p2 = it["prompt"].replace("isolated on pure white background", f"isolated on a flat solid {WORD[it['key']]} background")
    out = i2i(prompt=p2, negative_prompt=NEG.replace("gradient background", "white background, gradient"), image=init, strength=0.32,
              num_inference_steps=34, guidance_scale=6.0, generator=torch.Generator("cuda").manual_seed(s)).images[0]
    white.save(f"{OUT}/{it['id']}-s{s}-white.png")   # 12-18: full-detail original; the keyer keeps it inside the tree
    out.save(f"{OUT}/{it['id']}-s{s}.png"); print(f"{n}/{len(todo)}", it["id"], s, flush=True)
print("all done", flush=True)
