"""12-18 align each Gemini half to its input (photo part): best dx, dy, scale on the reeds / ivy line / water rows,
where the new picture must meet the untouched photo. Prints mean abs error per candidate."""
import numpy as np
from PIL import Image
UP = 80
for name, rows in (("west", (150, 330)), ("east", (150, 420))):
    a = np.asarray(Image.open(f"in-{name}.png").convert("L"), float); h, w = a.shape
    o = Image.open(f"out-{name}.png").convert("L")
    best = None
    for s in (.98, .99, 1.0, 1.01, 1.02):
        W, H = round(w * s), round(h * s); b = np.asarray(o.resize((W, H), Image.LANCZOS), float)
        for dy in range(-8, 9, 2):
            for dx in range(-8, 9, 2):
                y0, y1 = UP + rows[0], min(h, UP + rows[1]); x0, x1 = 20, w - 20
                yy0, xx0 = y0 + dy, x0 + dx
                if yy0 < 0 or yy0 + (y1 - y0) > H or xx0 < 0 or xx0 + (x1 - x0) > W: continue
                e = np.abs(a[y0:y1, x0:x1] - b[yy0:yy0 + y1 - y0, xx0:xx0 + x1 - x0]).mean()
                if best is None or e < best[0]: best = (e, s, dx, dy)
    e0 = np.abs(a[UP + rows[0]:UP + rows[1], 20:w - 20] - np.asarray(o.resize((w, h), Image.LANCZOS), float)[UP + rows[0]:UP + rows[1], 20:w - 20]).mean()
    print(name, "plain err %.1f" % e0, "best err %.1f scale %.2f dx %d dy %d" % best)
