"""12-19 live add-ons: copy lanterns + plants from the ivy beta into /home (wall/living/addons) and relax
(living/addons), give every add-on its "needs", write addons/live.json, make plants read the scene's own path, and
build relax's small plant pack (relax is public; the global library is owner-only). Copies only, deletes nothing."""
import json, os, shutil

W = "/home/user/nuc-homelab/web/public/wall"
R = "/mnt/vault/media/screensaver/app"
B = W + "/ivy-beta/app/addons"
LIVE = [W + "/living/addons", R + "/living/addons"]
NEED = {"hang": ["trees"], "lanterns": ["water"], "plants": ["path"]}


def wjson(p, obj):
    with open(p, "w") as f:
        json.dump(obj, f, indent=1); f.write("\n")


for base in LIVE:
    for n in ("lanterns", "plants"):
        shutil.copytree(f"{B}/{n}", f"{base}/{n}", dirs_exist_ok=True)
for base in [B] + LIVE:
    for n, nd in NEED.items():
        p = f"{base}/{n}/addon.json"; c = json.load(open(p)); c["needs"] = nd
        c["note_needs"] = "12-19: loaded only on scenes that have these (Living.features: water, trees, path)"
        wjson(p, c)
    p = base + "/plants/addon.js"; s = open(p).read()
    old, new = "const P = c.path, far", "const P = L.scene.path || c.path, far"
    if new not in s:
        assert s.count(old) == 1; s = s.replace(old, new)
        with open(p, "r+") as f:
            f.write(s); f.truncate()
for base in LIVE:
    wjson(base + "/live.json", ["hang", "lanterns", "plants"])

lib, out = "/mnt/vault/media/ai-art/web/scene-library", R + "/living/addons/plants/pack"
os.makedirs(out, exist_ok=True)
only = ["hydrangea", "border", "foxglove", "white ivy", "allium", "plantain", "arrowhead", "smartweed"]
files, kb = set(), 0
for f in ("approved-ivy-pond.json", "approved-any.json"):
    d = [x for x in json.load(open(f"{lib}/{f}")) if any(o in x.get("species", "").lower() for o in only)]
    wjson(f"{out}/{f}", d)
    for x in d:
        for k in ("file", "fl"):   # 12-19: "fl" = the flower overlay layers.js also loads (3 were 404 on relax)
            if x.get(k):
                files.add(x[k]); shutil.copy(f"{lib}/{x[k]}", out)
kb = sum(os.path.getsize(f"{out}/{f}") for f in files) / 1024
wjson(f"{out}/library.json", [x for x in json.load(open(f"{lib}/library.json")) if x["file"] in files])
print("relax pack", len(files), "files", round(kb), "KB")
p = R + "/living/addons/plants/addon.json"; c = json.load(open(p)); c["lib"] = "living/addons/plants/pack/"
c["note_lib"] = "12-19 relax is public, the global library is owner-only: a copy of just the pictures this add-on can pick (rerun install_addons_live.py when the library changes)"
wjson(p, c)
print("ok")
