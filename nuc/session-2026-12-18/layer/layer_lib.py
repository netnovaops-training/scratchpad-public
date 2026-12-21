"""Scene library generator (12-18), LayerDiffuse on RealVisXL v5: every item comes out as a transparent RGBA picture,
drawn and alpha'd by the model itself (no backdrop, no keying). Re-runnable: an item whose master exists is skipped.
Each picture is scored by check_sprite.check as it is made; a failure re-rolls with a new seed (3 tries) and every
verdict goes to checks.jsonl. Pilot items (one per kind) run first.
Run in the PC `imagine` container:  HF_HOME=/models/hf PYTHONPATH=/models/pylib:/models/layerdiffuse:/models/layer \
  python /models/layer/layer_lib.py [--pilot] [--only=<id-prefix>]
Out: /models/layer/out/<id>-s<seed>.webp (master, q92 colour + lossless alpha), items.json, checks.jsonl.
Jason 12-18: rocks/pebbles/grass are seen from the side at eye level, from a short distance at a low angle (never top-down)."""
import os, sys, json, time
sys.path.insert(0, "/models/layer")
OUT = "/models/layer/out"; os.makedirs(OUT, exist_ok=True)
SEEDS = [11, 23]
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
HANG = ["cluster of acorns on an oak twig", "two pine cones hanging from a pine twig", "cluster of maple seed samaras",
        "sweetgum seed balls hanging on a twig", "southern magnolia seed pod", "long catalpa bean pods hanging",
        "honey locust pods hanging", "red apples hanging on a branch", "crabapples hanging on a twig",
        "ripe persimmons hanging on a branch", "pawpaw fruit hanging", "pecans in husks on a twig", "wild grape cluster on a vine",
        "american holly berries on a sprig", "red dogwood berries on a twig", "pink eastern redbud blossoms on a twig",
        "white flowering dogwood blossoms on a branch", "white southern magnolia flower on a branch"]

ROCKS = ["small pile of smooth river pebbles", "three smooth grey river stones", "a medium mossy granite rock",
         "a large weathered granite boulder", "a large mossy boulder with lichen", "a flat limestone slab rock",
         "a low pile of fieldstones", "a single round grey stone"]

GRASS = ["a patch of green lawn grass", "a single tuft of tall wild grass", "a clump of tall meadow grass with seed heads",
         "a tuft of fine fescue grass", "a clump of dry golden autumn grass", "a patch of clover and grass"]

PHOTO = "photorealistic, natural soft daylight, highly detailed, sharp focus"
ISO = "one single isolated object with empty space all around it, nothing touching the edges"   # 12-18 pilot: crowns/rocks filled the frame as texture
SIDE = "seen from the side at eye level from a few metres away, low angle view across the ground, not from above"
items = []
def add(id_, kind, species, part, season, prompt, w, h):
    items.append(dict(id=id_, kind=kind, species=species, part=part, season=season, prompt=prompt, w=w, h=h))
for t in TREES:
    s = t.replace(" ", "-")
    add(f"tree-{s}-whole-summer", "tree", t, "whole", "summer", f"a single {t} tree in summer, the entire tree fully visible from the roots to the very top of the crown, natural shape typical of a {t}, {PHOTO}", 896, 1344)
    # 12-18 pilot: crown/trunk come from cutting each whole tree at its trunk top (library_build.py), so they match
    if False: add(f"tree-{s}-crown-summer", "part", t, "crown", "summer", f"the leafy crown of a {t} tree in summer, only the canopy of leaves and small branches, no trunk, {ISO}, {PHOTO}", 1152, 896)
    if False: add(f"tree-{s}-trunk", "part", t, "trunk", "any", f"the bare trunk of a {t} tree with root flare and the first thick limbs, detailed bark, no leaves, {ISO}, {PHOTO}", 768, 1344)
    add(f"tree-{s}-limb-summer", "part", t, "limb", "summer", f"a single long leafy branch of a {t} tree in summer, {ISO}, {PHOTO}", 1344, 768)
    if t not in EVERGREEN:
        add(f"tree-{s}-whole-autumn", "tree", t, "whole", "autumn", f"a single {t} tree in autumn with fall colour leaves, the entire tree fully visible from the roots to the very top of the crown, {PHOTO}", 896, 1344)
for sh in SHRUBS:
    add("shrub-" + sh.replace(" ", "-"), "shrub", sh, "whole", "summer", f"a {sh}, the whole plant with its base, {SIDE}, {ISO}, {PHOTO}", 1152, 896)
for g in GROUND:
    add("ground-" + g.replace(" ", "-").replace("'", ""), "ground", g, "whole", "summer", f"{g}, the whole clump with its base, {SIDE}, {ISO}, {PHOTO}", 1152, 896)
for hg in HANG:
    add("hang-" + hg.replace(" ", "-"), "hang", hg, "addon", "any", f"{hg}, {ISO}, {PHOTO}", 1024, 1024)
for fr in ("apple", "persimmon", "crabapple", "pear"):
    add(f"overhang-{fr}", "overhang", fr, "limb", "autumn", f"a long leafy {fr} tree branch heavy with hanging ripe fruit, reaching sideways, {ISO}, {PHOTO}", 1344, 768)
for rk in ROCKS:
    add("rock-" + rk.replace(" ", "-"), "rock", rk, "whole", "any", f"{rk} resting on the ground, {SIDE}, {ISO}, {PHOTO}", 1152, 896)
for gr in GRASS:
    add("grass-" + gr.replace(" ", "-"), "grass", gr, "whole", "autumn" if ("autumn" in gr or "golden" in gr) else "summer", f"{gr}, the whole clump with its base, {SIDE}, {ISO}, {PHOTO}", 1152, 896)
# 12-18 Jason: pebble scatter - loose single pebbles and tiny clusters, many seeds, dotted along paths in layers by the
# engine (random size / turn / tint) so they look unintentionally placed, never one baked picture
PEBBLES = ["a single small smooth grey river pebble", "a single small brown speckled pebble", "a single flat tan pebble",
           "two small smooth pebbles side by side", "a tiny cluster of three gravel stones", "a single small white quartz pebble"]
PEBBLE_SEEDS = [11, 23, 37, 51, 67, 83]
for pb in PEBBLES:
    add("pebble-" + pb.replace(" ", "-"), "pebble", pb, "whole", "any", f"{pb} lying on the ground, seen from a distance at a low angle, {SIDE}, {ISO}, {PHOTO}", 1024, 1024)

# 12-18 Jason: library pieces must match the scene they go in ("similar plants as in the scenery but more realistic";
# the red plant and boxwood balls did not fit the ivy-pond meadow). Scene sets are drawn first, ids scene-<scene>-...,
# and library_build.py writes them to approved-<scene>.json so a scene only picks its own plants.
LOOK = {"ivy-pond": "soft hazy summer daylight, muted natural greens"}   # 12-18: "meadow pond ... landscape photograph" drew full-frame scenery (4 of 9 failed)
SCENE = {"ivy-pond": [
    ("grass", "a tall dense clump of green reed canary grass with thin arching blades"),
    ("grass", "a tall clump of green common reed grass with soft feathery seed heads"),
    ("grass", "a clump of soft rush, dark green upright stems"),
    ("grass", "a low clump of green sedge grass at a water's edge"),
    ("ground", "a clump of tall meadowsweet with fluffy creamy white flower heads among green leaves"),
    ("ground", "a clump of wild Queen Anne's lace with flat white lacy flower umbels on tall thin stems"),
    ("ground", "a clump of white yarrow flowers on tall stems among meadow grass"),
    ("ground", "a mixed clump of tall green meadow grasses with a few small white wildflowers"),
    ("tree", "a broad mature English oak tree with a dense rounded dark green summer crown"),
    ("tree", "a mature weeping willow tree with long green trailing branches"),
    ("tree", "an old wild oak tree with a crooked uneven trunk, a broken limb and irregular crown"),
    ("tree", "a wild hawthorn tree with a crooked leaning trunk and scruffy crown"),
    ("shrub", "a scruffy wild elder bush with uneven untrimmed branches"),
    ("shrub", "a wild dog rose bush tangled with brambles and weeds"),
    # 12-18 Jason: show-stoppers - water plants and tall long-stem flowers; hydrangea drawn pale blue so the engine can
    # recolour only its blooms (library_build.py splits the flower pixels into a -fl layer)
    ("water", "a small cluster of pink water ivy flowers with round green ivy pads, seen from the side at a low angle"),
    ("water", "a sacred lotus plant with tall stems, large round green leaves held up high and big pink lotus flowers"),
    ("water", "a clump of tall blue flag iris with long sword leaves and blue iris flowers on long stems"),
    # 12-19 Jason: foreground wild onions / garlic / lake-bed weeds, and algae that is "not nasty, just more realistic".
    # A/B 12-19: "wild onions" alone drew camas spikes, so the botanical cue (Allium, ball-shaped head) is spelled out
    ("ground", "a clump of wild onions, Allium, thin hollow grass-like green leaves and round ball-shaped pale lilac flower heads on thin stalks"),
    ("ground", "a clump of wild garlic, Allium, broad green leaves and round ball-shaped clusters of small starry white flowers"),
    ("ground", "a clump of water plantain at a lake edge, broad oval green leaves and an airy branched spray of tiny pale pink flowers"),
    ("ground", "a clump of broadleaf arrowhead, arrow-shaped green leaves on tall stalks and small white three-petal flowers"),
    ("ground", "a clump of pink smartweed growing on a muddy lake shore, green lance-shaped leaves and small pink flower spikes"),
    # 12-18 Jason: algae scrapped. ("water", "a small floating patch of fresh bright green duckweed and a little soft green algae on calm clear water, clean and natural, seen from the side at a low angle"),
    # 12-18 Jason: hydrangeas like his garden-flower set (soft pastel pink / cream mopheads) as "big bushy bushes";
    # the pale-blue one is dropped. Pink base: the engine hue-shifts blooms to purple / blue
    ("ground", "a big lush rounded hydrangea bush, wider than tall, densely covered in many large soft pastel pink and cream mophead flower heads, fresh green leaves"),
    ("ground", "a big lush rounded hydrangea bush, wider than tall, densely covered in many large creamy white mophead flower heads, fresh green leaves"),
    # 12-18 Jason photos: "like this or more bountiful" - blush-white mopheads with lime-green centres, and a
    # panicle hydrangea bush with pink-and-white cone flowers
    ("ground", "an abundant low mounded bigleaf hydrangea bush overflowing with dozens of big round white mophead flowers blushed soft pink with lime green centres, dark green leaves"),
    ("ground", "a large abundant panicle hydrangea bush covered in many tall cone shaped flower heads, creamy white tips fading to strawberry pink, dark green leaves, dark red stems"),
    # 12-18 Jason: "a new layer that holds different kinds of plants like the hydrangeas": cottage border plants
    # that sit beside hydrangeas on a pond bank; the word "border" puts them in the beta's mixed front row
    ("ground", "a full border clump of pink astilbe with feathery plumes over ferny dark leaves"),
    ("ground", "a full border clump of big blue green hosta leaves with pale lavender flower spikes"),
    ("ground", "a full border clump of orange and yellow daylilies with arching strap leaves"),
    ("ground", "a full border clump of tall garden phlox with rounded heads of soft pink flowers"),
    ("ground", "a full border clump of purple japanese iris with sword leaves"),
    ("ground", "a low full border mound of lady's mantle with soft chartreuse flower froth and round leaves"),
    ("ground", "a full border clump of lush green ostrich fern fronds"),
    ("ground", "tall purple foxglove flower spikes on long stems with leaves at the base"),
    ("ground", "a clump of tall white ivy flowers on long green stems")]}
for sc, lst in SCENE.items():
    for kind, sp in lst:
        tid = f"scene-{sc}-{kind}-" + "-".join(sp.split()[1:6]).replace("'", "").replace(",", "")
        if any(i["id"] == tid for i in items): tid += "-2"   # 12-18: the two hydrangea prompts share their first words
        if kind == "tree":
            # 12-18: "broad mature oak" drew trunk close-ups filling the frame (3 of 4): ask for a lone tree seen from far
            add(tid, "tree", sp, "whole", "summer", f"{sp}, standing alone, seen from far away, small in the frame with empty space above and on both sides, the entire tree fully visible from the roots to the very top of the crown, {ISO}, {LOOK[sc]}, {PHOTO}", 1152, 1152)   # 12-18: broad oak crowns were cut off at the sides of 896 wide
        else:
            # 12-19: "full border clump" / "abundant" prompts painted whole garden scenes (alpha 100%, 11 items failed every try):
            # the same framing that fixed the trees 12-18
            add(tid, kind, sp, "whole", "summer", f"{sp}, the whole clump with its base, a single isolated plant standing alone, small in the frame with empty space above and on both sides, the entire plant fully visible, {SIDE}, {ISO}, {LOOK[sc]}, {PHOTO}", 1152, 896)
# 12-18 Jason: trees "really stand out" - bases to blend each foot in (the engine tints them to the photo's own grass
# colour at that spot) and skins (moss / ivy / lichen) painted onto trunks; generic, so any scene can use them -> "any"
BASES = ["a low wide collar of green meadow grass tufts, much wider than tall",
         "a low wide patch of green grass with a few small mossy rocks",
         "a low wide patch of green ferns and grass",
         "a low wide patch of clover, small weeds and grass",
         "a low wide patch of fallen dry leaves, twigs and a little grass",
         # 12-18 Jason: "not every tree is going to have a perfect trunk and well trimmed area" - untidy feet too
         "a low scruffy wild bush with weeds growing through it, much wider than tall",
         "a low wide tangle of brambles and tall weeds",
         "a low wide overgrown tangle of nettles, docks and long grass"]
SKINS = ["a few scattered patches of bright green moss", "thin climbing ivy vine strands with small leaves",
         "a few scattered grey-green lichen patches"]
for b in BASES:
    add("scene-any-base-" + "-".join(b.split()[1:7]).replace(",", ""), "base", b, "addon", "any",
        f"{b}, alone with empty space above and on both sides, nothing behind it, {SIDE}, {ISO}, soft natural daylight, {PHOTO}", 1344, 768)
for k in SKINS:
    add("scene-any-skin-" + "-".join(k.split()[1:6]).replace(",", ""), "skin", k, "addon", "any",
        f"{k}, isolated on nothing, flat front view, {ISO}, {PHOTO}", 1024, 1024)
SCENE_SEEDS = [7, 19, 31, 43]

KIND_CHECK = {"water": "shrub", "base": "shrub", "skin": "skin", "pebble": "rock", "tree": "tree", "part": "part", "shrub": "shrub", "ground": "shrub", "hang": "rock", "overhang": "part", "rock": "rock", "grass": "shrub"}

def main():
    args = sys.argv[1:]
    pilot = "--pilot" in args
    only = next((a.split("=", 1)[1] for a in args if a.startswith("--only=")), "")
    json.dump(items, open(f"{OUT}/items.json", "w"), indent=1)
    first = {}
    for it in items: first.setdefault((it["kind"], it["part"]), it["id"])
    order = [it for it in items if it["id"] in first.values()] + [it for it in items if it["id"] not in first.values()]
    # 12-18 Jason: scene plants first, then whole tree sprites (back of the scene), then hanging cones/pods/fruit,
    # then fruit branches, then the rest (more foreground variety)
    rank = lambda it: 0 if it["id"].startswith("scene-") else {"tree": 1, "hang": 2, "overhang": 3}.get(it["kind"], 4)
    order = sorted(order, key=rank)
    if pilot: order = order[:len(first)]
    if only: order = [it for it in order if it["id"].startswith(only)]
    import ld_core
    from check_sprite import check
    p = ld_core.load(); log = open(f"{OUT}/checks.jsonl", "a")
    todo = [(it, s) for it in order for s in (PEBBLE_SEEDS if it["kind"] == "pebble" else SCENE_SEEDS if it["id"].startswith("scene-") else SEEDS) if not os.path.exists(f"{OUT}/{it['id']}-s{s}.webp")]
    print(f"{len(todo)} to draw", flush=True)
    for n, (it, s) in enumerate(todo, 1):
        for k in range(3):
            seed = s + 1000 * k; t = time.time()
            im = ld_core.draw(p, it["prompt"], seed, w=it["w"], h=it["h"])
            r = check(im, it["part"] if it["part"] in ("trunk", "limb") else KIND_CHECK[it["kind"]])
            log.write(json.dumps({"id": it["id"], "seed": seed, "try": k, "ok": r["ok"], "why": r["why"], "secs": round(time.time() - t, 1)}) + "\n"); log.flush()
            if r["ok"]: im = ld_core.detail(p, im, it["prompt"], seed)   # 12-19 Jason "much better when the images are much larger": 1.6x detail pass, passing pictures only
            if r["ok"] or k == 2:
                im.save(f"{OUT}/{it['id']}-s{s}.webp", quality=92, alpha_quality=100, method=5)
                if not r["ok"]: open(f"{OUT}/{it['id']}-s{s}.FAIL", "w").write(json.dumps(r["why"]))
                break
        print(f"{n}/{len(todo)} {it['id']} s{s} ok={r['ok']} tries={k + 1}", flush=True)
    print("all done", flush=True)

if __name__ == "__main__":
    main()
