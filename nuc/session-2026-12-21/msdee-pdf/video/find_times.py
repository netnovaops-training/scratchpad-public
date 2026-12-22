"""12-21: caption/part times from the finished MP4 (no re-recording). Finds when each part card and each caption
first appears, matches them in order to out/<who>-steps.json, writes times x SLOW (the slowed copy) back into it.
  python find_times.py mom|casey|jason [slow=2]"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
WHO = sys.argv[1]; SLOW = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
OUT = Path(__file__).with_name("out"); V = OUT / f"print-dammit-how-to-{WHO}.mp4"
FPS = 10
def frames(vf, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(V), "-vf", f"fps={FPS},{vf},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.int16)
full = frames("crop=824:1800:128:60", 41, 90)           # the page area
cap = frames("crop=784:300:148:1530", 196, 75)          # caption band (bottom of the page)
# card: almost the whole page one flat colour (the Part title card)
flat = np.array([(np.abs(f - np.median(f)) < 12).mean() for f in full])
card = flat > 0.80
# caption change: the caption band changes a lot from the frame before, and stays changed (not a 1-frame flicker)
d = np.abs(np.diff(cap, axis=0)).mean(axis=(1, 2))
steps = json.loads((OUT / f"{WHO}-steps.json").read_text())
ev = []
i = 0
while i < len(full):
    if card[i] and (i == 0 or not card[i - 1]):
        ev.append(("card", i / FPS))
    i += 1
cards = [t for k, t in ev]
print(WHO, "cards found:", len(cards), "expected:", sum(1 for s in steps if not s[0] and (s[1].startswith("Part ") or s[1].startswith("That"))) + 1)
print("card times:", [round(t, 1) for t in cards])
np.save(OUT / f"{WHO}-capdiff.npy", d); np.save(OUT / f"{WHO}-card.npy", card)
