"""build_home_living.py - 12-17: package the Living engine + finished scene packs for /home (gated wall path).
Writes new/living/: engine files (living*.js minus sound/map, living.css, shader, moon, clouds, tune.json),
each scene folder (without *-orig.webp working copies and unused moment-*.mp4), a manifest with every path
prefixed "living/" (the page is /home/, the files /home/living/), and rotation.json (scene order for the daily pick).
Usage: python -I build_home_living.py [scene ids in rotation order]  (default: every scene in the preview manifest)"""
import json, shutil, sys, pathlib
SRC = pathlib.Path("../garden-scenes20/pond/web")
OUT = pathlib.Path("new/living")
if OUT.exists(): shutil.rmtree(OUT)   # literal build folder inside this script's own tree
OUT.mkdir(parents=True)
for f in ["living.js", "living-clouds.js", "living-shader.js", "living-sky.js", "living-story.js", "living.css",
          "moon.png", "tune.json"]:
    shutil.copy2(SRC / "living" / f, OUT / f)
shutil.copytree(SRC / "living" / "clouds", OUT / "clouds")
man = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
ids = [s["id"] for s in man["scenes"]]
pick = sys.argv[1:] or ids
def pre(v):
    """Prefix scene-relative paths (they start with a scene id) with living/."""
    if isinstance(v, str) and v.split("/")[0] in ids: return "living/" + v
    if isinstance(v, list): return [pre(x) for x in v]
    if isinstance(v, dict): return {k: (x if k == "id" else pre(x)) for k, x in v.items()}
    return v
man = pre(man)
for s in man["scenes"]: s["sounds"] = None
(OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
used = json.dumps(man)
for i in ids:
    d = OUT / i; d.mkdir()
    for f in (SRC / i).iterdir():
        if f.is_file() and f"living/{i}/{f.name}" in used: shutil.copy2(f, d / f.name)
(OUT / "rotation.json").write_text(json.dumps({"scenes": pick}, indent=1), encoding="utf-8")
tot = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
print(f"{OUT}: {sum(1 for p in OUT.rglob('*') if p.is_file())} files, {tot/1e6:.1f} MB, rotation {pick}")
