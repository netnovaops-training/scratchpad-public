"""12-19: contact sheet of the new carrier branches + xmas ornaments (on mid-grey) to pick by eye."""
from PIL import Image, ImageDraw
import glob, os, sys
fs = sorted(glob.glob("masters/carrier-*.webp")) + sorted(glob.glob("masters/xmas-*.webp"))
T = 220; cols = 6; rows = (len(fs) + cols - 1) // cols
sh = Image.new("RGB", (cols * T, rows * (T + 16)), (120, 128, 120)); d = ImageDraw.Draw(sh)
for i, f in enumerate(fs):
    im = Image.open(f).convert("RGBA"); im.thumbnail((T - 8, T - 8))
    x, y = (i % cols) * T, (i // cols) * (T + 16)
    sh.paste(im, (x + (T - im.width) // 2, y + (T - im.height) // 2), im)
    a = Image.open(f).getchannel("A"); bb = a.point(lambda v: 255 if v > 8 else 0).getbbox()
    d.text((x + 4, y + T), os.path.basename(f)[:-5] + (" EDGE" if bb and (bb[0] < 3 or bb[1] < 3 or bb[2] > a.width - 3) else ""), fill=(255, 255, 255))
sh.save("sheet_new.jpg", quality=82); print(len(fs))
