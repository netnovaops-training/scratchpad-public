"""pick_cadet.py - the space-cadet set (2026-12-08, Jason "Go") -> 160 px WebP in final_cadet/, same crop as
pick_moods.py. Calm = out/preview/cadet85/<slug>.webp, moods = out/preview/cadetmoods/<slug>-<mood>-<k>.webp
(k from REDO, default 0). Also final_cadet/review.jpg (one row per card: calm + 5 moods) to check by eye.
Deployed to NUC ~/nuc-homelab/web/public/wall/icons/ (same file names as the batch 4 set, which is backed up)."""
from pathlib import Path
from PIL import Image, ImageDraw

from gen_moods import PICK   # card order; pick_moods.py is not imported: it rewrites final/ when imported

MOODS = ["action", "drama", "celebration", "busy", "frantic"]


def icon(src, dst):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    c = int(min(w, h) * 0.80)   # trim the empty backdrop so the object fills the tile (as pick_moods.py)
    im.crop(((w - c) // 2, (h - c) // 2, (w + c) // 2, (h + c) // 2)).resize((160, 160), Image.LANCZOS) \
      .save(dst, "WEBP", quality=82, method=6)


# slug-mood -> seed k, for moods redone after the review (fake text or lost object)
# Seed 0 Tickets moods printed fake "TICKET" text (0.8+): redone at 0.6 (k=1); frantic-1 still had red text -> k=2
# (0.55). automations-busy-0 lost the nodes -> k=1. pdf-frantic: both seeds turned the stapler into a ship; kept 0.
REDO = {"todo-action": 1, "todo-drama": 1, "todo-celebration": 1, "todo-busy": 1, "todo-frantic": 2,
        "automations-busy": 1, "grab-frantic": 2}   # 12-09 grab-frantic-0 drew a video-site logo, -1 lost the claw
here = Path(__file__).parent
pv, fin = here / "out/preview", here / "final_cadet"
fin.mkdir(exist_ok=True)

for slug in PICK:
    icon(pv / "cadet85" / f"{slug}.webp", fin / f"{slug}.webp")
    for mood in MOODS:
        k = REDO.get(f"{slug}-{mood}", 0)
        icon(pv / "cadetmoods" / f"{slug}-{mood}-{k}.webp", fin / f"{slug}-{mood}.webp")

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
sheet.save(fin / "review.jpg", quality=86)
print(len(list(fin.glob("*.webp"))), "webp,", sum(p.stat().st_size for p in fin.glob("*.webp")) // 1024, "KB")
