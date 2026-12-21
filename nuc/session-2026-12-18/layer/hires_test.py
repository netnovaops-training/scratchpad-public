"""A/B one prompt: native single pass vs draw_hi (detail pass at 1.6x). Saves both plus timings."""
import sys, time
sys.path.insert(0, "/models/layer"); import ld_core
P = ("a clump of wild onions growing on a lake shore, tall hollow green leaves and round pale lilac flower heads, "
     "the whole clump with its base, side view at eye level, isolated, photorealistic, highly detailed")
p = ld_core.load()
import os
if not os.path.exists("/models/layer/ab-native.png"): ld_core.draw(p, P, 11, 1152, 896).save("/models/layer/ab-native.png")
t = time.time(); ld_core.draw_hi(p, P, 11, 1152, 896).save("/models/layer/ab-hi.png"); print("hi", round(time.time() - t), "s", flush=True)
