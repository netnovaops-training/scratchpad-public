"""Make check sheets for the 20 garden scenes: one row per scene, columns summer/autumn/winter/night.
Usage: python -X utf8 sheet.py out sheets   -> sheets/scenes-1.jpg (scenes 1-10), scenes-2.jpg (11-20).
Missing pictures show as a grey box with the name, so a partial run still makes a sheet.
Outcome: not yet run (2026-12-17).
"""
import sys, json, pathlib
from PIL import Image, ImageDraw, ImageFont

src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
dst.mkdir(exist_ok=True)
jobs = json.load(open(pathlib.Path(__file__).with_name("jobs.json")))
looks = ["summer", "autumn", "winter", "night"]
keys = list(dict.fromkeys(pathlib.Path(j["out"]).stem.rsplit("-", 1)[0] for j in jobs))
W, H, LAB = 480, 270, 34
try:
    font = ImageFont.truetype("arial.ttf", 22)
except OSError:
    font = ImageFont.load_default()

for part in range(0, len(keys), 10):
    rows = keys[part:part + 10]
    sheet = Image.new("RGB", (W * 4 + 10 * 5, (H + LAB + 10) * len(rows) + 10), "#1b1b1b")
    d = ImageDraw.Draw(sheet)
    for r, key in enumerate(rows):
        y = 10 + r * (H + LAB + 10)
        for c, look in enumerate(looks):
            x = 10 + c * (W + 10)
            f = src / f"{key}-{look}.webp"
            if f.exists():
                sheet.paste(Image.open(f).convert("RGB").resize((W, H)), (x, y + LAB))
            else:
                d.rectangle([x, y + LAB, x + W, y + LAB + H], fill="#444")
            d.text((x + 4, y + 6), f"{part + r + 1}. {key} - {look}", fill="white", font=font)
    out = dst / f"scenes-{part // 10 + 1}.jpg"
    sheet.save(out, quality=82)
    print(out)
