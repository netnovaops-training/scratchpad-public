# Contact sheet of scene-library masters drawn since a time (run in imagine): passing ones on a mid-dark green-grey.
import os, sys, time
from PIL import Image
os.chdir("/models/layer/out"); since = time.time() - float(sys.argv[1]) * 60
fs = sorted(f for f in os.listdir(".") if f.split("-")[0] in ("tree","shrub","rock","pebble","grass","ground","hang","overhang") and f.endswith(".webp") and os.path.getmtime(f) > since and not os.path.exists(f[:-5] + ".FAIL"))
T = 200; cols = 8; rows = (len(fs) + cols - 1) // cols
sheet = Image.new("RGB", (cols * T, max(1, rows) * T), (58, 66, 60))
for i, f in enumerate(fs):
    im = Image.open(f).convert("RGBA"); im.thumbnail((T - 8, T - 8))
    sheet.paste(im, ((i % cols) * T + (T - im.width) // 2, (i // cols) * T + (T - im.height) // 2), im)
sheet.save("/tmp/sheet.jpg", quality=85); print(len(fs), "pictures"); print("\n".join(fs))
