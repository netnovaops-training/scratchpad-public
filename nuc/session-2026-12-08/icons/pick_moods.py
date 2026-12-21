"""12-08 batch 4: the chosen mood picture per /home card -> 160 px WebP in final/ (same crop as pick_icons.py).
Picked by eye from out/moods2/sheet.jpg (run 2: strength 0.8, mood words first, mood background). Skipped seeds
with fake text (Code celebration 0 "1161", To-do frantic 1) or that lost the object (Code busy 1, Novashare busy 1).
Also makes the calm picture for the 5 owner extras, and final/moods_review.jpg (one row per card: calm, action,
drama, celebration, busy, frantic) for Jason to approve before it goes live."""
from pathlib import Path
from PIL import Image, ImageDraw

MOODS = ["action", "drama", "celebration", "busy", "frantic"]
# slug: seed per mood, in MOODS order
PICK = {"library": (0, 0, 1, 1, 1), "garden": (1, 0, 1, 1, 1), "us": (0, 0, 1, 0, 1), "reader": (1, 1, 0, 0, 1),
        "listen": (0, 0, 1, 0, 1), "recipes": (0, 0, 1, 0, 1), "todo": (0, 0, 1, 0, 0), "money": (0, 1, 0, 1, 1),
        "receipts": (0, 0, 1, 1, 1), "warranties": (1, 0, 0, 1, 1), "documents": (0, 0, 1, 0, 1), "pdf": (0, 1, 0, 0, 1),
        "utilities": (0, 0, 0, 0, 1), "code": (1, 1, 1, 0, 1), "containers": (0, 0, 1, 0, 0), "android": (0, 1, 0, 0, 1),
        "engine": (0, 0, 0, 1, 1), "logs": (0, 1, 0, 0, 1), "home": (0, 1, 0, 1, 1), "abyss": (0, 1, 0, 0, 1),
        "novashare": (0, 1, 0, 0, 1), "media": (0, 0, 1, 1, 1), "automations": (0, 0, 0, 0, 1)}
EXTRA_CALM = {"home": 0, "abyss": 2, "novashare": 1, "media": 1, "automations": 1}
here = Path(__file__).parent
out, fin = here / "out", here / "final"
fin.mkdir(exist_ok=True)


def icon(src, dst):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    c = int(min(w, h) * 0.80)   # trim the empty backdrop so the object fills the tile
    im.crop(((w - c) // 2, (h - c) // 2, (w + c) // 2, (h + c) // 2)).resize((160, 160), Image.LANCZOS) \
      .save(dst, "WEBP", quality=82, method=6)


for slug, k in EXTRA_CALM.items():
    icon(out / f"{slug}-{k}.webp", fin / f"{slug}.webp")
for slug, ks in PICK.items():
    for mood, k in zip(MOODS, ks):
        icon(out / "moods2" / f"{slug}-{mood}-{k}.webp", fin / f"{slug}-{mood}.webp")

t, pad = 120, 6
sheet = Image.new("RGB", (130 + 6 * (t + pad), 30 + len(PICK) * (t + pad)), "#1b1b24")
d = ImageDraw.Draw(sheet)
for i, m in enumerate(["calm"] + MOODS):
    d.text((130 + i * (t + pad), 8), m, fill="#ddd")
for r, slug in enumerate(PICK):
    y = 30 + r * (t + pad)
    d.text((8, y + t // 2), slug, fill="#ddd")
    for i, m in enumerate(["calm"] + MOODS):
        f = fin / (f"{slug}.webp" if m == "calm" else f"{slug}-{m}.webp")
        sheet.paste(Image.open(f).resize((t, t)), (130 + i * (t + pad), y))
sheet.save(fin / "moods_review.jpg", quality=86)
n = len(list(fin.glob("*.webp")))
print(n, "webp in final,", sum(p.stat().st_size for p in fin.glob("*.webp")) // 1024, "KB,",
      "largest", max(p.stat().st_size for p in fin.glob("*.webp")) // 1024, "KB")
