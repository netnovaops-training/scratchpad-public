"""sound_cuts.py - 12-17 Garden Live sound: find call "hotspots" in spot recordings (Jason: "chopped at different
hotspots and played ... sounds unique"). Decodes each file with ffmpeg (16 kHz mono), takes a 50 ms loudness envelope,
marks stretches clearly louder than the recording's own background (median + 4 x MAD), joins gaps < 0.35 s, keeps
0.25-6 s pieces padded 0.15 s. Writes audio/cuts.json {file: [[start, end], ...]}; sounds.json uses them and can be
edited by hand (move / delete a cut) with no re-render.
Outcome: written 2026-12-17."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
SR, HOP = 16000, 800
out = {}
for f in sys.argv[1:]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    n = len(x) // HOP
    env = np.sqrt((x[: n * HOP].reshape(n, HOP) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(env)
    db = np.convolve(db, np.ones(3) / 3, "same")
    med = np.median(db); mad = np.median(np.abs(db - med)) + 1e-6
    hot = db > med + 4 * mad
    cuts, i, t = [], 0, HOP / SR
    while i < n:
        if hot[i]:
            j = i
            while j < n and (hot[j] or (j + 7 < n and hot[j:j + 7].any())): j += 1
            a, b = max(0, i * t - .15), min(n * t, j * t + .15)
            if .25 <= b - a <= 6: cuts.append([round(a, 2), round(b, 2)])
            i = j
        i += 1
    out[Path(f).name] = cuts
    print(f"{Path(f).name}: {len(cuts)} hotspots, bg {med:.0f} dB, first {cuts[:3]}")
Path("audio/cuts.json").write_text(json.dumps(out, indent=1))
