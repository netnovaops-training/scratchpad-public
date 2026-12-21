"""12-18 lake flower previews: plant Jason's cut-out flowers (lake-flowers/cut/) on the painted bank stills.
Each head gets a short darker-green stem and a soft contact shadow so it sits in the foliage, not on top of it.
Usage: py -3.14 compose.py IN.png OUT.png"""
import sys
from PIL import Image, ImageDraw, ImageFilter
CUT = "D:/scratchpad/nuc/session-2026-12-17/home-living/lake-flowers/cut/"
# name, centre x, bottom y, height (scene px, 1536x832): small towards the back, bigger at the front
SPOTS = [("agapanthus", 150, 600, 95), ("daylily", 270, 540, 70), ("mallow", 420, 690, 85), ("coneflower", 555, 600, 60),
         ("hibiscus", 335, 790, 82), ("daylily", 90, 760, 90)]
im = Image.open(sys.argv[1]).convert("RGBA")
for n, cx, by, h in SPOTS:
    f = Image.open(CUT + n).convert("RGBA")
    w = round(f.width * h / f.height); f = f.resize((w, h), Image.LANCZOS)
    top = by - h - round(h * .45)                                     # head sits above a stem ~45 % of its height
    d = ImageDraw.Draw(im)
    d.line([(cx, top + h - 4), (cx + 3, by)], fill=(46, 82, 38, 255), width=max(2, h // 22))
    sh = Image.new("L", (w, h), 0); sh.paste(f.getchannel("A")); sh = sh.filter(ImageFilter.GaussianBlur(6)).point(lambda v: v * .35)
    im.paste((10, 20, 8, 255), (cx - w // 2 + 5, top + 6), sh)
    im.alpha_composite(f, (cx - w // 2, top))
im.convert("RGB").save(sys.argv[2], quality=86)
