"""beforeafter.py - old vs re-cut sprite side by side on dark + mid grey (white halos show). Usage: py -3 beforeafter.py OLDDIR NEWDIR OUT.png [names...]"""
import pathlib, sys
from PIL import Image, ImageDraw
old, new, out = map(pathlib.Path, sys.argv[1:4]); names = sys.argv[4:] or sorted(p.name for p in new.glob("*.webp"))
T = 200; s = Image.new("RGB", (4 * T, len(names) * (T + 14)), (20, 20, 20)); d = ImageDraw.Draw(s)
for i, n in enumerate(names):
    for j, (dirp, lab) in enumerate(((old, "old"), (new, "new"))):
        if not (dirp / n).exists(): continue
        im = Image.open(dirp / n).convert("RGBA"); im.thumbnail((T - 8, T - 8))
        for k, bgc in enumerate(((28, 34, 40), (128, 128, 128))):
            bg = Image.new("RGBA", (T, T), bgc + (255,)); bg.alpha_composite(im, ((T - im.width) // 2, (T - im.height) // 2))
            s.paste(bg.convert("RGB"), ((j * 2 + k) * T, i * (T + 14)))
        d.text((j * 2 * T + 3, i * (T + 14) + T), f"{lab} {n}", fill=(255, 220, 120))
s.save(out); print("Outcome:", len(names), "pairs ->", out)
