"""12-21: put video times on every step without re-recording. Part cards found by colour (find_cards.py logic) anchor
each part; steps inside a part are spread by caption length between anchors (parts 4-6 sit under the open viewer,
so their cards are not visible; they share the 3 -> 7 span). Times are for the SLOW copy (x2).
  python add_times.py mom|casey|jason"""
import json, subprocess, sys
from pathlib import Path
import numpy as np
WHO = sys.argv[1]; FPS = 10; SLOW = 2.0
OUT = Path(__file__).with_name("out"); V = OUT / f"print-dammit-how-to-{WHO}.mp4"
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(V), "-vf", f"fps={FPS},crop=824:1800:128:60,scale=41:90",
                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
f = np.frombuffer(raw, np.uint8).reshape(-1, 90, 41, 3).astype(np.int16)
sat = (f.max(axis=3) - f.min(axis=3)).mean(axis=(1, 2)); k = int(np.argmax(sat[: 12 * FPS]))
col = np.median(f[k].reshape(-1, 3), axis=0)
on = (np.abs(f - col).sum(axis=3) < 40).mean(axis=(1, 2)) > 0.6
runs = []
i = 0
while i < len(on):
    if on[i]:
        j = i
        while j < len(on) and on[j]: j += 1
        runs.append((i / FPS, (j - i) / FPS)); i = j
    else:
        i += 1
cards = []
for s, l in runs:              # a run of ~7 s = intro card (4 s) + Part 1 card (3.2 s) back to back
    cards.append(s)
    if l > 6: cards.append(s + 4.0)
steps = [list(x[:2]) for x in json.loads((OUT / f"{WHO}-steps.json").read_text())]
logged = json.loads((OUT / f"{WHO}-steps.json").read_text())
if logged and all(len(x) == 3 for x in logged) and not (OUT / f"{WHO}-steps.json.timed").exists():
    # a new recording logs its own times (walkthrough.py): just scale them to the slowed copy
    (OUT / f"{WHO}-steps.json").write_text(json.dumps([[a, b, round(c * SLOW, 1)] for a, b, c in logged], indent=1))
    (OUT / f"{WHO}-steps.json.timed").write_text("x")
    print(WHO, "times from the recording log, x", SLOW); sys.exit(0)
# anchors: intro, P1, P2, P3, P7..P11, end  (P4-P6 hidden)
want = [0, 1, 2, 3, 7, 8, 9, 10, 11, 12]
assert len(cards) == len(want), (len(cards), cards)
anchor = dict(zip(want, cards)); end = len(f) / FPS
# nominal timeline: card 3.2 s, each caption ~ its length (min 3.5 s) + 2.7 s tap allowance
nom, t, part = [], 0.0, 0
for pic, w in steps:
    if not pic and (w.startswith("Part ") or w.startswith("That")):
        part = 12 if w.startswith("That") else int(w.split()[1].rstrip(":"))
        nom.append((t, part)); t += 3.2
    else:
        nom.append((t, part)); t += 2.7 + max(3.5, len(w) / 16)
keys = sorted(p for p in anchor if p)   # intro card has no step
nk = {p: next(n for n, q in nom if q == p) for p in keys}
xs = [nk[p] for p in keys] + [t]; ys = [anchor[p] for p in keys] + [end]
real = np.interp([n for n, _ in nom], xs, ys)
start = anchor[0]
out = [[pic, w, round(float(r) * SLOW, 1)] for (pic, w), r in zip(steps, real)]
out.insert(0, ["", "intro", round(start * SLOW, 1)]) if False else None
(OUT / f"{WHO}-steps.json").write_text(json.dumps(out, indent=1))
print(WHO, "slow length", round(end * SLOW), "s; parts:", [(w.split(':')[0], f"{int(r//60)}:{int(r%60):02d}") for p, w, r in out if w.startswith("Part")])
