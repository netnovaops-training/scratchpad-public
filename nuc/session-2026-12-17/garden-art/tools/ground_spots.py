"""Ground + spots (Jason 12-17). v1 (strongest horizontal edge) caught mountain and treeline edges: replaced.
Now: learn the ground from the bottom 12% of the picture (median colour + spread, low texture), mark every pixel that
looks like it, and walk UP from the bottom: the ground line is where fewer than 40% of a row is ground for 3 rows
running. Spots: candidates on a grid below the line whose base patch is ground (so hedges, trunks and posts in the
foreground are skipped), spread apart, nearest first. Each spot: x, y (base, 0..1 of the picture) and s (size
from distance: 0 at the horizon line, 1 at the bottom edge).
Out: JSON {name: {"g": line, "spots": [[x, y, s], ...]}} + a sheet (red line, green spots). Usage: IN OUT SHEET"""
import json, sys, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src, out, sheet = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
res, thumbs = {}, []
for f in sorted(src.glob("*.webp")):
    full = Image.open(f).convert("RGB"); W, H = full.size
    sm = full.resize((200, round(200 * H / W))).filter(ImageFilter.GaussianBlur(1))
    a = np.asarray(sm, dtype=np.float32); h, w, _ = a.shape
    gray = a.mean(axis=2); tex = np.zeros_like(gray)
    tex[1:-1, 1:-1] = np.abs(gray[2:, 1:-1] - gray[:-2, 1:-1]) + np.abs(gray[1:-1, 2:] - gray[1:-1, :-2])
    base = a[int(h * .88):].reshape(-1, 3)
    med = np.median(base, axis=0); mad = np.median(np.abs(base - med), axis=0)
    tol = np.maximum(mad * 3.2, 14)
    ground = (np.abs(a - med) < tol).all(axis=2) & (tex < max(18, np.percentile(tex[int(h * .88):], 90) * 1.3))
    frac = np.convolve(ground.mean(axis=1), np.ones(3) / 3, mode="same")
    line, run = h - 1, 0
    for r in range(h - 1, int(h * .25), -1):
        run = run + 1 if frac[r] < .4 else 0
        if run >= 3: line = r + 3; break
        line = r
    g = line / h
    if g < .45: g = .62                                   # 12-17: a line up in the sky (rockies-spring-night) = missed; use a typical lawn edge
    hz = max(.2, g - .06)                                   # the horizon sits a little above where the lawn ends
    cand = []
    for y in np.linspace(g + .05, .97, 7):
        for x in np.linspace(.06, .94, 13):
            yy, xx = int(y * h), int(x * w); r = max(2, int(4 * (y - hz) / (1 - hz) + 2))
            patch = ground[max(0, yy - r): yy + 1, max(0, xx - r): xx + r + 1]
            if patch.size and patch.mean() > .8: cand.append((x, y))
    spots = []
    for x, y in sorted(cand, key=lambda c: -c[1]):          # nearest first, keep them apart
        s = (y - hz) / (1 - hz)
        if all(abs(x - X) > .12 * (s + .3) or abs(y - Y) > .06 for X, Y, _ in spots): spots.append((round(x, 3), round(y, 3), round(s, 2)))
        if len(spots) >= 10: break
    res[f.stem] = {"g": round(g, 3), "spots": spots}
    t = full.resize((320, round(320 * H / W))); d = ImageDraw.Draw(t); Y = int(g * t.size[1])
    d.line([(0, Y), (t.size[0], Y)], fill=(255, 0, 80), width=2)
    for x, y, s in spots:
        cx, cy, rr = x * t.size[0], y * t.size[1], 2 + 5 * s; d.ellipse([cx - rr, cy - rr / 2, cx + rr, cy + rr / 2], outline=(0, 255, 90), width=2)
    d.text((4, 4), f"{f.stem} g={g:.2f} n={len(spots)}", fill=(255, 255, 0)); thumbs.append(t)
json.dump(res, open(out, "w"), separators=(",", ":"))
cols = 6; tw, th = thumbs[0].size; rows = (len(thumbs) + cols - 1) // cols
S = Image.new("RGB", (cols * tw, rows * th), "white")
for i, t in enumerate(thumbs): S.paste(t, ((i % cols) * tw, (i // cols) * th))
S.save(sheet, quality=80)
print(len(res), "few spots (<3):", [k for k, v in res.items() if len(v["spots"]) < 3][:12])
