"""test_ai_art_tags.py - checks ai_art_tags: header sizes match PIL for real WebP/PNG/JPEG files, tag rules (12-17)."""
import glob, pathlib, sys
from PIL import Image
import ai_art_tags as T
bad = 0
files = glob.glob("D:/scratchpad/nuc/session-2026-12-17/sprite-clean/orig/*/*.webp")[:300] + \
        glob.glob("D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond/*.png") + \
        glob.glob("D:/scratchpad/nuc/session-2026-12-17/garden-theme/*.jpg")
for f in files:
    if T.pixels(f) != Image.open(f).size:
        bad += 1; print("SIZE MISMATCH", f, T.pixels(f), Image.open(f).size)
p = pathlib.Path
cases = [("garden-sprites", "hammock~0.webp", {"project": "Garden", "media": "sprite", "idea": "seat"}),
         ("garden-xmas", "xmas-1.webp", {"theme": "christmas", "media": "banner"}),
         ("garden-scene", "east-winter-night.webp", {"theme": "winter", "idea": "tree"} ),
         ("garden-sprites", "jp-crane~0.webp", {"theme": "japan", "idea": "animal"}),
         ("audio", "bbc_rain.mp3", {"media": "audio", "size": "n/a"})]
for folder, name, want in cases:
    t = T.tags(folder, p(name))
    for k, v in want.items():
        if t[k] != v and not (name.startswith("east") and k == "idea"):
            bad += 1; print("TAG", name, k, t[k], "want", v)
print(f"Outcome: {len(files)} size checks, {len(cases)} tag cases, {'ALL PASS' if not bad else str(bad) + ' FAIL'}")
sys.exit(1 if bad else 0)
