"""key_icons.py (2026-12-18): green-screen key for the /home botanical card icons.

Input: the imagine batch output (RealVisXL on flat #00FF00). Output: transparent RGBA webp masters (memory rule:
scene art is cut once to RGBA masters, never re-cut from flat pictures), trimmed to the subject, 192 px, plus a
contact sheet on the dark card colour so Jason can pick one of the 3 variants per card.

Usage: python key_icons.py RAW_DIR OUT_DIR
Key: a pixel is background when green clearly beats red and blue (g - max(r, b) > 60); a soft band 25..60 gets
partial alpha; green spill on kept edge pixels is pulled down to max(r, b).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 192


def key(im: Image.Image) -> Image.Image:
    a = np.asarray(im.convert("RGB")).astype(np.int32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lead = g - np.maximum(r, b)
    alpha = np.clip((60 - lead) * 255 // 35, 0, 255).astype(np.uint8)   # lead>=60 -> 0, lead<=25 -> 255
    g2 = np.where(lead > 0, np.maximum(r, b), g)                         # despill
    out = np.dstack([r, g2, b, alpha]).astype(np.uint8)
    rgba = Image.fromarray(out, "RGBA")
    box = rgba.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    if box:
        rgba = rgba.crop(box)
    rgba.thumbnail((SIZE, SIZE), Image.LANCZOS)
    sq = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sq.paste(rgba, ((SIZE - rgba.width) // 2, (SIZE - rgba.height) // 2))
    return sq


def main(raw: str, out: str) -> None:
    raw_p, out_p = Path(raw), Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    files = sorted(raw_p.glob("*.webp"))
    for f in files:
        key(Image.open(f)).save(out_p / f.name, "WEBP", lossless=True)
    # contact sheet: one row per card kind, 3 variants, on the summer card colour
    kinds = sorted({f.stem.rsplit("-", 1)[0] for f in files})
    sheet = Image.new("RGBA", (3 * (SIZE + 16) + 16, len(kinds) * (SIZE + 16) + 16), (31, 45, 36, 255))
    for y, k in enumerate(kinds):
        for x in range(3):
            p = out_p / f"{k}-{x + 1}.webp"
            if p.exists():
                im = Image.open(p)
                sheet.alpha_composite(im, (16 + x * (SIZE + 16), 16 + y * (SIZE + 16)))
    sheet.convert("RGB").save(out_p / "_sheet.jpg", quality=88)
    print(f"keyed {len(files)}; sheet {out_p / '_sheet.jpg'}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
