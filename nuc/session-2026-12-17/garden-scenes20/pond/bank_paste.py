"""bank_paste.py - 12-18: one bank layout for every season (so one foliage/water mask fits all). Pastes the repainted
left bank of bank2/base.png (ellipses E1 E2 E3, feathered) into each season tree still. Spring/autumn are then
recoloured lightly by run_bank_seasons.sh (inpaint 0.5 keeps the layout). Usage: py -3.14 bank_paste.py"""
from PIL import Image, ImageDraw, ImageFilter
src = Image.open("bank2/base.png").convert("RGB"); W, H = src.size
m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
for cx, cy, rx, ry in [(95, 600, 135, 280), (360, 540, 310, 280), (720, 760, 230, 90)]:
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
m = m.filter(ImageFilter.GaussianBlur(10))
import os; os.makedirs("bank3", exist_ok=True)
for n in ["spring", "summer-a", "summer-b", "autumn-a", "autumn-b"]:
    t = Image.open(f"trees2/ivy-{n}.png").convert("RGB"); t.paste(src, (0, 0), m); t.save(f"bank3/{n}-c.png")
print("Outcome: pasted bank into 5 season stills")
