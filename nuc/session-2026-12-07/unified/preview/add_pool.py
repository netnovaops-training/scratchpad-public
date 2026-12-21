"""add_pool.py - add 8 more GPU pictures per card colour to the preview pools (P2-UI-one-ticket-app-beta round 3,
2026-12-07; Jason: "the inside of the cards have no life, generate some more art").

Usage: py -3 add_pool.py [N_PER_ROLE]      (default 8; run in this folder after gen_art.py cards2 finished)
Reads ../../art/cards2/card2-<i>-<style>-<role>.webp (RealVisXL, local GPU, manifest.jsonl there), picks N per role
round-robin over the role's subjects so one subject does not repeat, and writes img/g-<role>-<8..>.jpg at 960 px wide
(the round 1 set is g-<role>-0..7 at 640 px; heroes are up to 820 px wide, so the new ones are bigger).
build_preview.py picks every img/g-*.jpg up into the pools; beta_preview.py serves g-<role>-<0..99>.jpg.
Re-runs overwrite the same names with the same picks. The rest of cards2 goes in the Drive zip.
OUTCOME 2026-12-07: see the session README.
"""
import collections
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "../../art/cards2"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8
by = collections.defaultdict(lambda: collections.defaultdict(list))   # role -> subject index -> files
for f in sorted(SRC.glob("card2-*.webp")):
    i, _style, role = f.stem.split("-")[1:4]
    by[role][(int(i) // 3) % 25].append(f)
for role, subs in sorted(by.items()):
    order, k = [], 0
    while len(order) < N and any(subs.values()):
        for s in sorted(subs):
            if subs[s] and len(order) < N:
                order.append(subs[s].pop((k + s) % len(subs[s])))   # vary the style between subjects
        k += 1
    for j, f in enumerate(order):
        im = Image.open(f).convert("RGB")
        im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS).save(HERE / f"img/g-{role}-{8 + j}.jpg", quality=80, optimize=True)
    print(role, len(order), "->", ", ".join(f.stem for f in order))
