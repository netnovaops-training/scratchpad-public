"""make_backdrop.py (2026-12-18): turn the garden photos (wall/garden/robin/) into /home body-backdrop slides.

Why: Jason asked for his garden pictures as the page background under the cards, "cleaned up with a script or a
filter". The originals are small (~450x300), so they are used soft: upscaled to 1280 wide, auto-contrast, a little
more colour, then a pre-baked blur. Baking the blur here (not CSS filter: blur) keeps phones from re-blurring a
full-screen layer every frame.

Usage: python make_backdrop.py SRC_DIR OUT_DIR
Writes OUT_DIR/NNN.webp and OUT_DIR/index.json (list of file names). Skips photos under 300 px on the short side
and near-black or near-flat frames (nothing to show through a blur).
Verified 2026-12-18 on the 171-photo robin/ set: see README.md for the count kept.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageStat

W = 1280          # backdrop width; blurred, so more pixels buy nothing
BLUR = 7          # px at 1280 wide; enough to read as a soft garden, not as a photo competing with cards
QUALITY = 62      # webp; blurred images compress well, ~40-70 KB each


def keep(im: Image.Image) -> bool:
    """True if the photo has enough light and contrast to be worth a slide."""
    if min(im.size) < 300:
        return False
    st = ImageStat.Stat(im.convert("L"))
    return 40 < st.mean[0] < 225 and st.stddev[0] > 25


def clean(im: Image.Image) -> Image.Image:
    """Auto-contrast, a touch more colour, scale to W wide (portrait gets centre-cropped to 3:2), soft blur."""
    im = ImageOps.exif_transpose(im).convert("RGB")
    if im.height > im.width:   # portrait: take the middle 3:2 band so every slide covers the page the same way
        h = int(im.width * 2 / 3)
        top = (im.height - h) // 2
        im = im.crop((0, top, im.width, top + h))
    im = ImageOps.autocontrast(im, cutoff=1)
    im = ImageEnhance.Color(im).enhance(1.12)
    im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    return im.filter(ImageFilter.GaussianBlur(BLUR))


def main(src: str, out: str) -> None:
    src_p, out_p = Path(src), Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    names = []
    for f in sorted(src_p.glob("*.webp")):
        with Image.open(f) as im:
            if not keep(im):
                continue
            name = f"{len(names) + 1:03d}.webp"
            clean(im).save(out_p / name, "WEBP", quality=QUALITY, method=6)
            names.append(name)
    (out_p / "index.json").write_text(json.dumps(names), encoding="utf-8")
    print(f"kept {len(names)} of {len(list(src_p.glob('*.webp')))}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
