"""12-18 Jason: "For prerendered ... don't show the wrong perspective backgrounds" (items stay).
Removes sloped-ground / high-overlook scenes from garden/index-v2.json "scene" list (files stay on disk).
Picked by eye from sheet1-4.png. Run on the NUC in ~/nuc-homelab/web/public/wall."""
import json, shutil
P = "garden/index-v2.json"
DROP = ["alaska-spring-day", "alaska-summer-night", "alaska-winter-day",          # tilted snow slope / water edge
        "rockies-autumn-day", "rockies-autumn-night", "rockies-spring-day",       # ground slopes across the frame
        "rockies-summer-day", "rockies-winter-day"] + \
       [f"west-{s}-{m}" for s in ("autumn", "spring", "summer", "winter")        # all west: hillside overlook, camera high
        for m in ("day", "evening", "morning", "night", "wet")]
shutil.copy2(P, P + ".before-persp-1218")
d = json.load(open(P))
before = len(d["scene"])
d["scene"] = [n for n in d["scene"] if n not in DROP]
with open(P, "r+") as f:               # in place, same inode
    f.seek(0); json.dump(d, f, separators=(",", ":")); f.truncate()
print(before, "->", len(d["scene"]))
