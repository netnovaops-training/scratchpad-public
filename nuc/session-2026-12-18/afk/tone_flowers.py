# 12-18 Jason: under the /home lake banner, only real plant photos, re-saved in the theme's colours.
# Bakes each light flower (garden/flower-light.json) into one flat WebP per palette (no alpha):
# keeps the photo's light and shade, pulls its colour toward the palette tone, lifts it a little so dark cards sit on it.
# Usage: tone_flowers.py <src dir> <out dir>   -> <out>/<palette>/<name>.webp   (skips files already made)
import sys, pathlib
from PIL import Image, ImageOps
TONES = {"moss": (111, 143, 95), "lake": (95, 138, 147), "dusk": (154, 122, 142)}
PULL, LIFT = .62, .16          # share of the tone colour; how much toward white
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
for f in sorted(src.glob("*.webp")):
    im = Image.open(f).convert("RGB"); grey = ImageOps.grayscale(im)
    for pal, t in TONES.items():
        o = out / pal / f.name
        if o.exists(): continue
        o.parent.mkdir(parents=True, exist_ok=True)
        tinted = ImageOps.colorize(grey, black=tuple(int(c * .25) for c in t), white=(246, 244, 236), mid=t)
        mixed = Image.blend(im, tinted, PULL)
        mixed = Image.blend(mixed, Image.new("RGB", im.size, (244, 242, 234)), LIFT)
        mixed.save(o, "WEBP", quality=80, method=6)
print("done")
