import sys, time, os
sys.path.insert(0, "/models/layer")
import ld_core
os.makedirs("/tmp/ldtest", exist_ok=True)
t = time.time(); p = ld_core.load(); print("load", round(time.time() - t, 1), flush=True)
J = [("oak", "a single mature white oak tree, entire tree fully visible from roots to top, trunk and full leafy crown, photorealistic, natural daylight, highly detailed bark and leaves"),
     ("willow", "a single weeping willow tree, entire tree fully visible from roots to top, long drooping branches, photorealistic, natural daylight, highly detailed"),
     ("pine", "a single eastern white pine tree, entire tree fully visible from roots to top, photorealistic, natural daylight, highly detailed needles and bark"),
     ("boulder", "a single granite boulder with moss, photorealistic, natural daylight, highly detailed")]
for n, pr in J:
    for s in (11, 23):
        t = time.time(); im = ld_core.draw(p, pr, s, w=1024 if n == "boulder" else 896, h=1024 if n == "boulder" else 1344)
        im.save(f"/tmp/ldtest/{n}-s{s}.png"); print(n, s, im.mode, im.size, round(time.time() - t, 1), flush=True)
