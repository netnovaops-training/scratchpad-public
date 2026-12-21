"""scan_masks.py - flag garden sprites whose cut-out is bad (Jason 12-17: "find all the sprites that have improper
masking, flag them"). Read-only on a copy of web/public/wall/garden.
Checks per image:
  no-alpha    : no transparency channel at all (whole rectangle shows)
  no-cutout   : under 3 % of pixels transparent (background left in)
  white-box   : opaque near-white pixels touching the image border (a white backdrop that was never removed)
  white-fringe: of the opaque pixels on the cut edge, over 30 % are near-white (a halo that glows on dark pages)
Writes flags.csv (file, problems, numbers) and sheet-flagged-N.png pages (each sprite on dark + mid grey, so a
white halo shows). Usage: py -3 scan_masks.py ORIGDIR OUTDIR
Outcome: written 2026-12-17; results in README.md.
"""
import csv, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows, flagged = [], []
for f in sorted(src.rglob("*")):
    if f.suffix.lower() not in (".png", ".webp"):
        continue
    im = Image.open(f)
    probs, info = [], {}
    if "A" not in im.getbands():
        probs.append("no-alpha")
        im = im.convert("RGBA")
    else:
        im = im.convert("RGBA")
    a = np.asarray(im)
    al, rgb = a[..., 3].astype(int), a[..., :3].astype(int)
    white = (rgb.min(-1) > 215) & ((rgb.max(-1) - rgb.min(-1)) < 25)
    opaque = al > 200
    info["transparent"] = round(float((al < 20).mean()), 3)
    if info["transparent"] < 0.03 and "no-alpha" not in probs:
        probs.append("no-cutout")
    # white touching the border: flood fill from every border pixel through opaque near-white pixels
    m = Image.fromarray(((white & opaque) * 255).astype(np.uint8))
    h, w = al.shape
    d = ImageDraw.Draw(m)
    arr = np.asarray(m)
    for x, y in [(x, 0) for x in range(0, w, 4)] + [(x, h - 1) for x in range(0, w, 4)] + \
                [(0, y) for y in range(0, h, 4)] + [(w - 1, y) for y in range(0, h, 4)]:
        if m.getpixel((x, y)) == 255:
            ImageDraw.floodfill(m, (x, y), 128)
    info["white_box"] = round(float((np.asarray(m) == 128).mean()), 3)
    if info["white_box"] > 0.02:
        probs.append("white-box")
    # fringe: opaque pixels within 2 px of transparent ones
    trans = Image.fromarray(((al < 20) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    edge = opaque & (np.asarray(trans) > 0)
    info["fringe_white"] = round(float((white & edge).sum() / max(edge.sum(), 1)), 3)
    if edge.sum() > 50 and info["fringe_white"] > 0.30:
        probs.append("white-fringe")
    rel = f.relative_to(src).as_posix()
    rows.append({"file": rel, "problems": " ".join(probs), **info, "size": f"{w}x{h}"})
    if probs:
        flagged.append((rel, im, probs))

out.mkdir(parents=True, exist_ok=True)
with open(out / "flags.csv", "w", newline="") as fh:
    wr = csv.DictWriter(fh, fieldnames=["file", "problems", "transparent", "white_box", "fringe_white", "size"])
    wr.writeheader(); wr.writerows(rows)

T, per = 180, 24                                      # contact sheets: 6 x 4 tiles, each half dark / half grey
for p in range(0, len(flagged), per):
    sheet = Image.new("RGB", (6 * T, 4 * (T + 16)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (rel, im, probs) in enumerate(flagged[p:p + per]):
        x, y = (i % 6) * T, (i // 6) * (T + 16)
        bg = Image.new("RGBA", (T, T), (25, 30, 35, 255))
        bg.paste((120, 120, 120, 255), (T // 2, 0, T, T))
        t = im.copy(); t.thumbnail((T - 8, T - 8))
        bg.alpha_composite(t, ((T - t.width) // 2, (T - t.height) // 2))
        sheet.paste(bg.convert("RGB"), (x, y))
        d.text((x + 2, y + T + 2), (rel.split("/")[-1][:22] + " " + probs[0])[:30], fill=(255, 220, 120))
    sheet.save(out / f"sheet-flagged-{p // per + 1}.png")
print(f"Outcome: {len(rows)} images, {len(flagged)} flagged:",
      {k: sum(k in r["problems"] for r in rows) for k in ("no-alpha", "no-cutout", "white-box", "white-fringe")})
