"""Contact sheet of every cut-out candidate for the given sprites, on a blue-grey card (12-17 recheck).
usage: candsheet.py OUT.jpg name..."""
import glob, sys, pathlib, os
from PIL import Image, ImageDraw
os.chdir(pathlib.Path(__file__).resolve().parent.parent)
rows = []
for n in sys.argv[2:]:
    c = [f"key/{n}.webp", f"redo-key/{n}.webp", *sorted(glob.glob(f"redo2-key/{n}~*.webp")), f"cut-final/{n}.webp", f"redo-cut/{n}.webp"]
    rows.append((n, [x for x in c if os.path.exists(x)]))
W = 220; cols = max(len(c) for _, c in rows)
sheet = Image.new("RGB", (W * cols, (W + 18) * len(rows)), (146, 168, 190)); d = ImageDraw.Draw(sheet)
for r, (n, cs) in enumerate(rows):
    for i, f in enumerate(cs):
        im = Image.open(f).convert("RGBA"); im.thumbnail((W - 8, W - 8))
        sheet.paste(im, (i * W + 4, r * (W + 18) + 16), im)
        d.text((i * W + 4, r * (W + 18) + 2), f"{n[:22]} {f.split('/')[0]}", fill=(0, 0, 0))
sheet.save(sys.argv[1], quality=82)
