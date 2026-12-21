"""Contact sheet for transparent sprites: each picture on dark, light and sky backgrounds, with its checker verdict.
Usage: sheet.py out.jpg file.png...   (12-18, reusable)"""
import sys
from PIL import Image, ImageDraw
from check_sprite import check
BG = [(18, 22, 28), (236, 236, 230), (120, 160, 205)]
out, files = sys.argv[1], sys.argv[2:]
T = 220; W = T * 3; rows = []
for f in files:
    im = Image.open(f).convert("RGBA"); b = f.replace("\\", "/").split("/")[-1]
    kind = ("rock" if b.startswith(("rock", "pebble", "hang")) or "boulder" in b else "limb" if b.startswith("overhang") or "-limb-" in b
            else "trunk" if "-trunk" in b else "tree" if b.startswith("tree") else "shrub")
    r = check(im, kind)
    im.thumbnail((T, T)); row = Image.new("RGB", (W, T + 22), (40, 40, 40))
    for i, c in enumerate(BG):
        tile = Image.new("RGBA", (T, T), c + (255,)); tile.alpha_composite(im, ((T - im.width) // 2, T - im.height))
        row.paste(tile.convert("RGB"), (i * T, 0))
    ImageDraw.Draw(row).text((6, T + 4), f.split("/")[-1] + ("  OK" if r["ok"] else "  FAIL: " + ", ".join(r["why"])), fill=(120, 230, 120) if r["ok"] else (255, 120, 110))
    rows.append(row)
cols = 2; H = rows[0].height; S = Image.new("RGB", (W * cols, H * ((len(rows) + cols - 1) // cols)), (40, 40, 40))
for i, r in enumerate(rows): S.paste(r, ((i % cols) * W, (i // cols) * H))
S.save(out, quality=88); print(out, S.size)
