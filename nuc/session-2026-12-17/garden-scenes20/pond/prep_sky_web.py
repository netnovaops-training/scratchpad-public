"""prep_sky_web.py - 12-17: copy sky assets into the preview (web/).
- web/<scene>/skypack.png: R = sky mask, G = far band (hills / mountains), B = depth (near = bright), one texture for
  sky.js (WebGL1 has few texture units on phones).
- web/clouds/*.webp (cloud cut-outs, not the rain photos: storm / overcast is drawn by the shader) + web/moon.png.
- web/meadow/: a second scene with wide open sky (ivy pond has only a thin strip), so the moon / sun burst / clouds
  can be seen. Foliage mask by automask.py; no water, no clips.
Adds "horizon" (lowest sky row, 0..1) to each scene.json from depth/sky-stats.json."""
import json, shutil, subprocess
from pathlib import Path
from PIL import Image
W, DEP = Path("web"), Path("depth")
stats = json.loads((DEP / "sky-stats.json").read_text())
md = W / "meadow"; md.mkdir(exist_ok=True)
Image.open("../out/meadow-summer.webp").convert("RGB").save(md / "base.webp", quality=88)
subprocess.run(["py", "-3", "automask.py", "../out/meadow-summer.webp", str(md), "meadow"], check=True)
(md / "meadow-foliage.png").replace(md / "foliage.png")
for f in ("meadow-water.png", "meadow-dips.json"): (md / f).unlink(missing_ok=True)
if not (md / "scene.json").exists():
    (md / "scene.json").write_text(json.dumps({"w": 1536, "h": 832, "place": {}, "moments": [], "water": False}, indent=1))
for scene in ("ivy-pond", "meadow"):
    sky = Image.open(DEP / f"{scene}-sky.png").getchannel("A"); far = Image.open(DEP / f"{scene}-far.png").getchannel("A")
    dep = Image.open(DEP / f"{scene}-depth.png").convert("L")
    Image.merge("RGB", (sky, far, dep)).save(W / scene / "skypack.png", optimize=True)
    sj = W / scene / "scene.json"; d = json.loads(sj.read_text()); d["horizon"] = stats[scene]["sky_bottom"] or 0.1
    sj.write_text(json.dumps(d, indent=1))
(W / "clouds").mkdir(exist_ok=True)
for f in Path("clouds").glob("*.webp"):
    if not f.name.startswith(("rain", "moon")): shutil.copy(f, W / "clouds" / f.name)
shutil.copy("moon-sky.png", W / "moon.png")
print("Outcome: skypack for ivy-pond + meadow, clouds", len(list((W / "clouds").glob("*.webp"))))
