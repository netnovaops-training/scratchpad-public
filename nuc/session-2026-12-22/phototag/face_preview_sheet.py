"""face_preview_sheet.py (2026-12-22): contact sheet of faces a looser match bar (0.45) would name.
Each row: the person's reference face (green border), then the new faces matched to them. Read-only.
Input M:\\phototag\\data\\face-045-preview.csv (did,name,ref_did,score,second). Output face-045-preview.jpg.
"""
import csv, collections, os
from PIL import Image, ImageDraw

D = r"M:\phototag\data"
rows = collections.defaultdict(list)
ref = {}
for did, nm, rd, s, s2 in csv.reader(open(os.path.join(D, "face-045-preview.csv"))):
    rows[nm].append((int(did), float(s)))
    ref[nm] = int(rd)
T, PER = 96, 14


def crop(did):
    p = os.path.join(D, "crops", f"{did // 1000:05d}", f"{did}.webp")
    try:
        im = Image.open(p).convert("RGB")
    except OSError:
        im = Image.new("RGB", (T, T), "gray")
    im.thumbnail((T, T))
    return im


lines = []
for nm, items in sorted(rows.items(), key=lambda x: -len(x[1])):
    items.sort(key=lambda x: -x[1])
    for i in range(0, len(items), PER):
        lines.append((nm if i == 0 else "", ref[nm], items[i:i + PER]))
W, H = 130 + (PER + 1) * (T + 4), len(lines) * (T + 18)
sheet = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(sheet)
for y, (nm, rd, items) in enumerate(lines):
    y0 = y * (T + 18)
    d.text((4, y0 + 40), nm, fill="black")
    sheet.paste(crop(rd), (130, y0)); d.rectangle((128, y0 - 1, 130 + T + 1, y0 + T + 1), outline="green", width=2)
    for k, (did, s) in enumerate(items):
        x = 130 + (k + 1) * (T + 4)
        sheet.paste(crop(did), (x, y0)); d.text((x, y0 + T + 2), f"{s:.2f} #{did}", fill="black")
sheet.save(os.path.join(D, "face-045-preview.jpg"), quality=85)
print(len(lines), "rows", {k: len(v) for k, v in rows.items()})
