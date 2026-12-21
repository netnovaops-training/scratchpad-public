"""recut.py - re-cut garden item sprites from their uncut originals (Jason 12-17: "remove the white mask we forgot").
Why: the live items were cut by a white key (white connected to the edge -> transparent). White parts of the object
itself (hammock fabric, hose centre, wheelbarrow tray, bench) were eaten and stray specks stayed.
Steps per item (inside local/rembg, CPU):
  1. BiRefNet (rembg birefnet-general, MIT) gives a soft mask from the object's shape, not its colour;
  2. islands: keep only blobs at least 4 % the size of the biggest (drops stray specks);
  3. pymatting estimate_foreground_ml: recolours the edge pixels from the object, not the studio backdrop
     (the white/grey halo goes);
  3b. backdrop holes (Jason 12-17 "what about the bike and hose"): areas INSIDE the mask that are the studio
     backdrop's own colour (sampled from the 4 corners, within 16 levels, flat) become transparent, so a wheel's
     spokes or the hose coil show the page through them. White OBJECTS stay: their white differs from the backdrop.
  4. crop to the object, WebP q80.
Usage: python recut.py LIST.tsv OUTDIR   (LIST: "<name>\t<raw path>" per line, paths as mounted in the container)
Outcome: written 2026-12-17; scores in compare.py output / README.md.
"""
import pathlib, sys
import numpy as np
from PIL import Image, ImageDraw
from rembg import new_session, remove
from pymatting import estimate_foreground_ml

MODEL = __import__("os").environ.get("REMBG_MODEL", "birefnet-general")   # 12-17: -lite fits in ~3 GB (full one OOMed at 10 GB)
sess = new_session(MODEL)
out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)


def keep_big(alpha):
    """Zero every blob (alpha > 40) smaller than 4 % of the largest blob; returns the cleaned alpha."""
    on = Image.fromarray(((alpha > 40) * 255).astype(np.uint8))
    lab = on.copy()
    blobs, a = [], np.asarray(lab)
    tag = 1
    ys, xs = np.nonzero(a == 255)
    work = lab
    for y, x in zip(ys, xs):
        if work.getpixel((int(x), int(y))) != 255:
            continue
        ImageDraw.floodfill(work, (int(x), int(y)), tag)
        blobs.append(tag); tag += 1
        if tag >= 255:
            break
    a = np.asarray(work)
    sizes = {t: int((a == t).sum()) for t in blobs}
    if not sizes:
        return alpha
    big = max(sizes.values())
    keep = np.isin(a, [t for t, s in sizes.items() if s >= 0.04 * big])
    grown = Image.fromarray((keep * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter").ImageFilter.MaxFilter(5))
    return (alpha * (np.asarray(grown) > 0)).astype(np.uint8)


for line in open(sys.argv[1], encoding="utf-8"):
    name, raw = line.rstrip("\n").split("\t")
    o = out / name
    if o.exists():
        continue
    rgb = Image.open(raw).convert("RGB")
    m = remove(rgb, session=sess, only_mask=True, post_process_mask=True)
    alpha = keep_big(np.asarray(m.convert("L")))
    px = np.asarray(rgb, dtype=np.float32)
    h, w = alpha.shape
    corners = np.concatenate([px[:8, :8].reshape(-1, 3), px[:8, -8:].reshape(-1, 3), px[-8:, :8].reshape(-1, 3), px[-8:, -8:].reshape(-1, 3)])
    bgc = np.median(corners, 0)
    near = (np.abs(px - bgc).max(-1) < 16)
    flat = Image.fromarray((near * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter").ImageFilter.MinFilter(5))
    holes = (np.asarray(flat) > 0) & (alpha > 0)
    if 0.002 * h * w < holes.sum() < 0.25 * (alpha > 40).sum():   # >25 % = a white object on white: leave it
        alpha = (alpha * ~holes).astype(np.uint8)
    img = np.asarray(rgb, dtype=np.float64) / 255
    fg = estimate_foreground_ml(img, alpha.astype(np.float64) / 255)
    rgba = np.dstack([(np.clip(fg, 0, 1) * 255).astype(np.uint8), alpha])
    im = Image.fromarray(rgba, "RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    im = im.crop(bb) if bb else im
    im.save(o, "WEBP", quality=80, method=6)
    print(name, im.size, o.stat().st_size // 1024, "KB", flush=True)
print("Outcome: recut done")
