"""score_series.py - pick the best background of each series by colour and quality (Jason 12-17: "pick the best of
the seasons backgrounds by color and quality and determine which one we want to keep of each series").
Series: /home scene2 = region + season (5 times of day each); garden-scenes20 = one scene (summer/autumn/winter/night).
Scores (each 0-1, ranked inside its series so a dark night is only compared with its own siblings):
  sharp  - variance of the Laplacian (fine detail, not mush)
  colour - Hasler-Susstrunk colourfulness
  light  - well exposed: few clipped pixels (<4 or >251) and mid-tones used
  score  = 0.45 sharp + 0.35 colour + 0.20 light (rank-normalised inside the series)
Failures (FAILURES.md: fish-eye / bent) are left out. Nothing is deleted: this only recommends.
Writes series-scores.csv and pick-NN.png sheets (best has a gold frame + KEEP).
Usage: py -3 score_series.py
Outcome: written 2026-12-17.
"""
import csv, glob, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FAIL = {"conservatory-summer", "conservatory-winter"}
groups = {}
for f in sorted(glob.glob("scene2/*.webp")):
    n = f.replace("\\", "/").split("/")[-1][:-5]
    r, s, t = n.split("-")
    if r == "british":
        continue                                      # Casey's set, off for now
    groups.setdefault(f"home {r} {s}", []).append((t, f))
for f in sorted(glob.glob("../garden-scenes20/out/*.webp")):
    n = f.replace("\\", "/").split("/")[-1][:-5]
    if n in FAIL:
        continue
    sc, v = n.rsplit("-", 1)
    groups.setdefault(f"scenes20 {sc}", []).append((v, f))


def metrics(path):
    """(sharpness, colourfulness, exposure) of one picture at 768 px wide."""
    im = Image.open(path).convert("RGB"); im = im.resize((768, round(768 * im.height / im.width)))
    a = np.asarray(im, dtype=np.float32)
    g = np.asarray(im.convert("L").filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], 1, 128)), np.float32)
    sharp = float(g.var())
    rg, yb = a[..., 0] - a[..., 1], 0.5 * (a[..., 0] + a[..., 1]) - a[..., 2]
    colour = float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))
    lum = a.mean(-1)
    clip = float(((lum < 4) | (lum > 251)).mean())
    spread = float(np.percentile(lum, 95) - np.percentile(lum, 5)) / 255
    return sharp, colour, max(0.0, spread - 2 * clip)


def rank01(v):
    """Rank-normalise a list to 0..1 (best = 1)."""
    order = np.argsort(np.argsort(v))
    return order / max(len(v) - 1, 1)


rows = []
for key, members in groups.items():
    m = np.array([metrics(f) for _, f in members])
    sc = 0.45 * rank01(m[:, 0]) + 0.35 * rank01(m[:, 1]) + 0.20 * rank01(m[:, 2])
    top = set(np.argsort(-sc)[:2].tolist())          # 12-17 Jason "keep 2 of the series that are the strongest"
    for i, (v, f) in enumerate(members):
        rows.append({"series": key, "variant": v, "file": f, "sharp": round(m[i, 0], 1), "colour": round(m[i, 1], 1),
                     "light": round(m[i, 2], 3), "score": round(float(sc[i]), 3), "keep": "KEEP" if i in top else ""})
# 12-17 Jason "maybe keep some night versions": nights are ranked against the other nights only (a night always
# loses to day on colour); the better half of them is kept as well (keep = "KEEP NIGHT").
nights = [r for r in rows if r["variant"] == "night" and not r["keep"]]
if nights:
    nm = np.array([[r["sharp"], r["colour"], r["light"]] for r in nights])
    ns = 0.45 * rank01(nm[:, 0]) + 0.35 * rank01(nm[:, 1]) + 0.20 * rank01(nm[:, 2])
    cut = np.median(ns)
    for r, v in zip(nights, ns):
        if v >= cut:
            r["keep"] = "KEEP NIGHT"
with open("series-scores.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

W, H, per = 240, 130, 8                                # one series per row, up to 5 pictures
keys = list(groups)
for p in range(0, len(keys), per):
    sheet = Image.new("RGB", (5 * W + 170, per * (H + 6)), (18, 18, 18)); d = ImageDraw.Draw(sheet)
    for j, key in enumerate(keys[p:p + per]):
        y = j * (H + 6); d.text((4, y + 4), key, fill=(255, 220, 120))
        for i, r in enumerate([r for r in rows if r["series"] == key]):
            x = 170 + i * W
            sheet.paste(Image.open(r["file"]).convert("RGB").resize((W - 6, H - 6)), (x + 3, y + 3))
            if r["keep"]:
                d.rectangle((x, y, x + W - 1, y + H - 1), outline=(255, 200, 40) if r["keep"] == "KEEP" else (120, 170, 255), width=3)
            d.text((x + 6, y + H - 20), f'{r["variant"]} {r["score"]:.2f} {r["keep"]}', fill=(255, 255, 255))
    sheet.save(f"pick-{p // per + 1:02d}.png")
print("Outcome:", len(groups), "series,", len(rows), "pictures; keeps:",
      sum(1 for r in rows if r["keep"] == "KEEP"), "best +", sum(1 for r in rows if r["keep"] == "KEEP NIGHT"), "nights")
