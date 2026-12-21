"""build_preview.py - 12-18: assemble the lake preview pack (Jason: option 3 bank, season trees, his flowers in
summer, Milky Way, brighter night, shooting stars) into preview-pack/ (engine files + ivy-pond/ pictures + masks).
Upload targets (separate from live): NUC wall/living-p/ and /screen preview/living/.
Usage: py -3.14 build_preview.py"""
import os, shutil, subprocess
from PIL import Image
OUT = "preview-pack"; LP = OUT + "/ivy-pond"
os.makedirs(LP, exist_ok=True)
COMPOSE = "D:/scratchpad/nuc/session-2026-12-17/home-living/lake-flowers/compose.py"
def webp(src, dst, q=82): Image.open(src).convert("RGB").save(dst, quality=q, method=6)
# summer stills get Jason's flowers planted at the front (compose.py); spring/autumn are plants only
for n, src in [("base", "bank2/base.png"), ("summer-a", "bank3/summer-a.png"), ("summer-b", "bank3/summer-b.png")]:
    subprocess.run(["py", "-3.14", COMPOSE, src, f"{OUT}/tmp-{n}.webp"], check=True)
    webp(f"{OUT}/tmp-{n}.webp", f"{LP}/{'base' if n == 'base' else 'base-' + n}.webp"); os.remove(f"{OUT}/tmp-{n}.webp")
for n in ["spring", "autumn-a", "autumn-b"]:
    webp(f"bank3/{n}.png", f"{LP}/base-{n}.webp")
shutil.copy("bank3/masks/foliage.png", LP + "/foliage.png"); shutil.copy("bank3/masks/water.png", LP + "/water.png")
for s in ["spring", "summer", "autumn", "winter"]:                 # Milky Way skies -> engine folder
    if os.path.exists(f"galaxy/{s}.png"):   # sky only: the renders end in a strip of ground / town glow, keep the top 68 %
        g = Image.open(f"galaxy/{s}.png").convert("RGB"); g.crop((0, 0, g.width, int(g.height * .68))).save(f"{OUT}/galaxy-{s}.webp", quality=80, method=6)
for f in ["living.js", "living-sky.js", "living-shader.js"]:
    shutil.copy("web/living/" + f, OUT + "/" + f)
print("Outcome:", sorted(os.listdir(OUT)), sorted(os.listdir(LP)))
