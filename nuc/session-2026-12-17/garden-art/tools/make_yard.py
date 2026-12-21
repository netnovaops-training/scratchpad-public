"""Yard life set (Jason 12-17: "Sunday chores in the yard" - statues, lawn characters, pet things, debris, neglected or
half-done work). Single solid objects with clean outlines on pure white, so the white cuts away cleanly (the
see-through wind spinner did not). Drawn 2 each."""
import json
WHITE = ("isolated on pure white background, single object centered, full object in frame, solid opaque object, "
         "clean sharp outline, studio product photo, photo of ")
NEG = ("scenery, landscape, background, grass field, sky, horizon, cropped, cut off, several objects, text, watermark, "
       "cartoon, illustration, blurry, transparent, wire, thin mesh")
ADD = {
 # statues and lawn characters
 "statue-frog": "a concrete garden frog statue", "statue-owl": "a stone garden owl statue", "statue-turtle": "a cast stone turtle garden statue",
 "statue-rabbit": "a weathered stone rabbit garden statue", "statue-angel": "a small stone cherub garden statue", "statue-deer": "a resin deer lawn ornament",
 "gnome-fishing": "a painted garden gnome holding a fishing rod", "duck-planter": "a ceramic duck planter with flowers",
 # pets
 "dog-bowl": "a stainless steel dog water bowl", "dog-toy-rope": "a chewed rope dog toy", "dog-house": "a small wooden dog house", "tennis-ball": "a worn green tennis ball",
 # debris and ground
 "sticks": "a few fallen dry sticks on the ground", "pinecones": "three brown pinecones on the ground", "branch-fallen": "a fallen dead tree branch",
 "molehill": "a small mound of fresh dirt molehill", "tree-roots": "exposed gnarled tree roots coming out of the dirt", "stump": "an old tree stump with moss",
 "rock-big": "a large grey granite boulder", "dead-bush": "a dead dry brown shrub", "dead-tree": "a small dead leafless tree",
 "leaf-pile": "a pile of brown autumn leaves", "acorns": "a small cluster of acorns",
 # chores in progress
 "leaf-bag-paper": "a full brown paper yard waste bag of leaves", "leaf-bag-black": "a full black plastic trash bag of leaves",
 "rake-leaning": "a metal leaf rake standing upright", "spigot-hose": "an outdoor water spigot on a short brick post with a coiled hose",
 "mulch-bags": "a stack of bags of brown mulch", "wheelbarrow-mulch": "a wheelbarrow full of wood mulch", "bucket-weeds": "a garden bucket full of pulled weeds",
 "gloves-kneeler": "garden gloves on a green kneeling pad", "trash-can": "a grey outdoor trash can with lid", "compost-bin": "a black plastic compost bin",
 "sprinkler": "a yellow lawn sprinkler", "hole-shovel": "a shovel stuck in a fresh dug hole with a dirt pile", "branch-pile": "a pile of pruned branches",
}
jobs = [{"out": f"yard/{n}~{k}.webp", "prompt": WHITE + d, "negative": NEG, "width": 1024, "height": 1024,
         "out_max": 1024, "seed": 71000 + 101 * k} for n, d in ADD.items() for k in range(2)]
json.dump(jobs, open("yard-jobs.json", "w"), indent=1); print(len(jobs))
