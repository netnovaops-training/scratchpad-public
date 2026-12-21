"""A/B: current prompt vs photography-structured prompt (subject, light, lens), same seed, detail LoRA on."""
import sys, os
sys.path.insert(0, "/models/layer")
import ld_core
os.makedirs("/tmp/ldcam", exist_ok=True)
p = ld_core.load()
A = "a single sugar maple tree in summer, the entire tree fully visible from the roots to the very top of the crown, natural shape typical of a sugar maple, photorealistic, natural soft daylight, highly detailed, sharp focus"
B = ("raw photo of a single sugar maple tree in summer standing alone, the entire tree fully visible from the roots to the very top of the crown, "
     "soft overcast natural light, shot on a 70-200mm telephoto lens at f/8 from a distance, true-to-life colour, fine bark and leaf texture")
for tag, pr in (("A", A), ("B", B)):
    for s in (11, 23):
        ld_core.draw(p, pr, s).save(f"/tmp/ldcam/maple-{tag}-s{s}.png"); print(tag, s, flush=True)
