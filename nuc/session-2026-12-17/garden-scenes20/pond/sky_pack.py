"""12-18 taller sky files for ivy-pond from the outpaint runs (sky/summer3-11.png, sky/winter2-11.png, 1536x1088):
band (top 256 px) as WebP, the photo below it (same 1536x832, only its sky repainted) as the new base / winter
still, and an open-sky mask for the band (PNG, alpha = sky): bright, blue-or-grey, low-texture pixels; trees out.
Run: python sky_pack.py OUTDIR"""
import sys, os
import numpy as np
from PIL import Image, ImageFilter
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
PAD = 256
def mask(band):
    a = np.asarray(band.convert("RGB")).astype(np.float32) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    v = a.max(-1); s = (v - a.min(-1)) / (v + 1e-4)
    tex = np.asarray(band.convert("L").filter(ImageFilter.FIND_EDGES)).astype(np.float32) / 255
    sky = (v > .5) & ((b >= g - .02) | (s < .12)) & (tex < .12)
    m = Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(2.5))
    rgba = Image.new("RGBA", band.size, (255, 255, 255, 0)); rgba.putalpha(m); return rgba
for name, src, base in (("summer", "sky/summer3-11.png", "base"), ("winter", "sky/winter2-11.png", "winter")):
    im = Image.open(src).convert("RGB")
    band = im.crop((0, 0, im.width, PAD)); pic = im.crop((0, PAD, im.width, im.height))
    band.save(f"{out}/sky-band{'' if name == 'summer' else '-winter'}.webp", quality=90)
    pic.save(f"{out}/{base}.webp", quality=90)
    if name == "summer": mask(band).save(f"{out}/sky-band-mask.png")
    mask(band).save(f"{out}/check-mask-{name}.png")
print("ok")
