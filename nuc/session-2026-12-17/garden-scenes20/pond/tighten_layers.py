"""tighten_layers.py - 12-17 (Jason: the turtle "glows and disappears" at night). Moment layers made by paint.py kept a
pale feathered oval of repainted water round the animal; at night it lit up. This keeps only pixels that differ from
the scene's base picture (the animal), soft-edged: alpha *= smoothstep(diff, 14, 42) after a small blur.
Usage: py -3 tighten_layers.py <scene folder>   (base.webp + *-layer.webp; originals kept as *-layer-orig.webp)
Outcome: run on ivy-pond 12-17; checked by crops (tighten-*.png)."""
import pathlib, sys
import numpy as np
from PIL import Image, ImageFilter

d = pathlib.Path(sys.argv[1])
base = np.asarray(Image.open(d / "base.webp").convert("RGB"), float)
for f in sorted(d.glob("*-layer.webp")):
    orig = d / f.name.replace("-layer.webp", "-layer-orig.webp")
    src = orig if orig.exists() else f
    im = Image.open(src).convert("RGBA")
    if not orig.exists():
        im.save(orig, lossless=True)
    a = np.asarray(im, float)
    diff = np.abs(a[..., :3] - base).max(axis=2)
    diff = np.asarray(Image.fromarray(diff.astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5)), float)
    k = np.clip((diff - 14) / 28, 0, 1); k = k * k * (3 - 2 * k)
    out = a.copy(); out[..., 3] = a[..., 3] * k
    Image.fromarray(out.astype(np.uint8), "RGBA").save(f, quality=90)
    ys, xs = np.nonzero(a[..., 3] > 40)
    box = (max(0, xs.min() - 30), max(0, ys.min() - 30), xs.max() + 30, ys.max() + 30)
    sheet = Image.new("RGB", ((box[2] - box[0]) * 2, box[3] - box[1]), (20, 30, 40))
    sheet.paste(Image.open(src).convert("RGBA").crop(box), (0, 0), Image.open(src).convert("RGBA").crop(box))
    t = Image.open(f).convert("RGBA").crop(box); sheet.paste(t, (box[2] - box[0], 0), t)
    sheet.save(f"tighten-{f.stem}.png")
    print(f.name, "kept alpha %.0f %%" % (100 * out[..., 3].sum() / max(1, a[..., 3].sum())))
