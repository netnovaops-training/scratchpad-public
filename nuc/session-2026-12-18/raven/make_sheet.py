# 12-18 raven: sprite sheet (9 columns, 256 px cells, RGBA) + a preview on sky blue from frames/<ver>/*.png
import sys, glob
from PIL import Image
v = sys.argv[1]; base = "D:/scratchpad/nuc/session-2026-12-18/raven/"
fs = sorted(glob.glob(base + f"frames/{v}/*.png")); s = Image.open(fs[0]).size[0]
cols = 9; rows = (len(fs) + cols - 1) // cols
sheet = Image.new("RGBA", (cols * s, rows * s), (0, 0, 0, 0))
for i, f in enumerate(fs): sheet.paste(Image.open(f), ((i % cols) * s, (i // cols) * s))
sheet.save(base + f"raven-fly-sheet-{v}.png")
prev = Image.new("RGB", sheet.size, (150, 170, 195)); prev.paste(sheet, (0, 0), sheet); prev.resize((cols * 96, rows * 96)).save(base + "sheet-preview.jpg", quality=85)
bb = [Image.open(f).getbbox() for f in fs]
print(len(fs), "frames", s, "px; bbox x", min(b[0] for b in bb), max(b[2] for b in bb), "y", min(b[1] for b in bb), max(b[3] for b in bb))
