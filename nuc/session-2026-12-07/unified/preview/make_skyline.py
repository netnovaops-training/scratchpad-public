"""make_skyline.py - turn a GPU skyline draft into img/skyline.png, a 1-bit alpha mask for the page bottom
(P2-UI-one-ticket-app-beta round 3, 2026-12-07; Jason: "black image at the bottom on white, white one on Nova").
Usage: py -3 make_skyline.py [DRAFT]   (default ../../art/skyline/skyline-0.webp)
Dark pixels (luminance < 80) become opaque, the rest transparent. CSS paints it with mask-image +
background-color:currentColor, so one file is black on Pure and white on Nova.
OUTCOME 2026-12-07: draft 0 picked from 4 and shipped, then DROPPED the same evening: Jason said the solid black banner
at the page bottom "was an ad". Replaced by faint code-drawn line art inside the white cards (ticket.js ART). Kept as a record.
"""
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "../../art/skyline/skyline-0.webp"
im = Image.open(src).convert("L")
w, h = im.size
a = im.point(lambda v: 255 if v < 80 else 0)
box = a.getbbox()                      # crop the empty sky above the tallest tower
a = a.crop((0, box[1], w, h)).resize((1200, round((h - box[1]) * 1200 / w)), Image.LANCZOS).point(lambda v: 255 if v > 127 else 0)
out = Image.new("LA", a.size, 0)
out.putalpha(a)
out.save(HERE / "img/skyline.png", optimize=True)
print("wrote img/skyline.png", a.size, (HERE / "img/skyline.png").stat().st_size, "bytes")
