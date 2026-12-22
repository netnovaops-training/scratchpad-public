"""Part-card times: frames where most of the page is the card colour (sampled from the intro card at 1 s)."""
import subprocess, sys
from pathlib import Path
import numpy as np
WHO = sys.argv[1]; FPS = 10
V = Path(__file__).with_name("out") / f"print-dammit-how-to-{WHO}.mp4"
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(V), "-vf", f"fps={FPS},crop=824:1800:128:60,scale=41:90",
                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
f = np.frombuffer(raw, np.uint8).reshape(-1, 90, 41, 3).astype(np.int16)
sat = (f.max(axis=3) - f.min(axis=3)).mean(axis=(1, 2)); k = int(np.argmax(sat[: 12 * FPS])); col = np.median(f[k].reshape(-1, 3), axis=0)   # intro card = most colourful frame in the first 12 s
frac = (np.abs(f - col).sum(axis=3) < 40).mean(axis=(1, 2))
on = frac > 0.6
starts = [i / FPS for i in range(len(on)) if on[i] and (i == 0 or not on[i - 1])]
lens = []
for s in starts:
    i = int(s * FPS); j = i
    while j < len(on) and on[j]: j += 1
    lens.append(round((j - i) / FPS, 1))
print(WHO, "card colour", col, "n", len(starts)); print([(round(s, 1), l) for s, l in zip(starts, lens)])
