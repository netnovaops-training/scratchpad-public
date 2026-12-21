"""12-08 batch 3, part 2/4: the chosen RealVisXL candidate per /home card -> 160 px WebP for the tile glyph.
Picked by eye from out/sheet.jpg; skipped the candidates with garbled fake text (Receipts #2, To-do #1/#2).
Writes final/<slug>.webp; copy to the NUC's ~/nuc-homelab/web/public/wall/icons/ (public: plain pictures only)."""
from pathlib import Path
from PIL import Image
PICK = {"library": 1, "garden": 3, "us": 2, "reader": 2, "listen": 0, "recipes": 2, "todo": 0, "money": 2,
        "receipts": 3, "warranties": 2, "documents": 0, "pdf": 3, "utilities": 0, "code": 1, "containers": 2,
        "android": 1, "engine": 2, "logs": 1}
here = Path(__file__).parent
(here / "final").mkdir(exist_ok=True)
for slug, k in PICK.items():
    im = Image.open(here / "out" / f"{slug}-{k}.webp").convert("RGB")
    w, h = im.size; c = int(min(w, h) * 0.80)          # trim the empty studio backdrop so the object fills the tile
    box = ((w - c) // 2, (h - c) // 2, (w + c) // 2, (h + c) // 2)
    im.crop(box).resize((160, 160), Image.LANCZOS).save(here / "final" / f"{slug}.webp", "WEBP", quality=82, method=6)
print(len(PICK), "icons,", sum(p.stat().st_size for p in (here / "final").glob("*.webp")) // 1024, "KB total")
