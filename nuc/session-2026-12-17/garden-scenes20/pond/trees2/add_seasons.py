"""12-18 step 3: add ivy-pond season tree stills to a deployed living/manifest.json (in place) - run in the living dir."""
import json, shutil, sys
d = sys.argv[1]; p = d + "/manifest.json"
shutil.copy2(p, p + ".before-trees-1218")
m = json.load(open(p))
for s in m["scenes"]:
    if s["id"] == "ivy-pond":
        s["seasons"] = {"spring": ["living/ivy-pond/base-spring.webp"], "summer": ["living/ivy-pond/base-summer-a.webp", "living/ivy-pond/base-summer-b.webp"],
                        "autumn": ["living/ivy-pond/base-autumn-a.webp", "living/ivy-pond/base-autumn-b.webp"]}
with open(p, "r+") as f:
    f.seek(0); json.dump(m, f); f.truncate()
print(p, "ok")
