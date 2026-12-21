# Count scene-library items whose masters are not drawn yet (run in the imagine container).
import json, os
os.chdir("/models/layer/out")
it = json.load(open("items.json")); S = [7, 19, 31, 43]
for pre in ("scene-ivy-pond", "scene-any"):
    sc = [i for i in it if i["id"].startswith(pre)]
    miss = sorted({i["id"] for i in sc for s in S if not os.path.exists("%s-s%d.webp" % (i["id"], s))})
    print(pre, len(sc), "items,", len(miss), "with a seed missing:", miss[:25])
print(len([i for i in it if not i["id"].startswith("scene-")]), "non-scene items")
