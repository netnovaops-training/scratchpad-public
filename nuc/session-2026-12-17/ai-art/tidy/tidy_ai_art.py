#!/usr/bin/env python3
"""tidy_ai_art.py - one-off move of /mnt/vault/media/ai-art/web from 21 flat folders to <project>/<media> (12-17).
Jason 12-17: "sort by project, media, idea, type, theme, size ... much more organized with an index ... under ai-art".
mv keeps each file's time, so the new build_ai_art.py finds them current and copies nothing again.
The two sprite sets that are split by idea (garden-sprites, garden-sprite) go to ai-art/old-2026-12-17/ (outside web/,
not served); the builder re-copies them from the wall into garden/sprites/{items,trees-beds,critters}.
Writes tidy-ai-art.log: one "mv OLD NEW" line per move = the rollback list (run them backwards to undo).
Usage: python3 tidy_ai_art.py [--dry-run]
Outcome: written 2026-12-17; run result in the session README.
"""
import pathlib, shutil, sys

WEB = pathlib.Path("/mnt/vault/media/ai-art/web")
OLD = pathlib.Path("/mnt/vault/media/ai-art/old-2026-12-17")
DRY = "--dry-run" in sys.argv
MOVES = [("pc-cards", "pc/cards"), ("pc-cards2", "pc/cards2"), ("pc-bg", "pc/backgrounds"), ("pc-sheets", "pc/sheets"),
         ("renders", "reports/renders"), ("cards", "tickets/cards"), ("home-icons", "home/icons"),
         ("garden-icons", "garden/icons"), ("garden-scene", "garden/scenes"), ("garden-sky", "garden/sky"),
         ("garden-xmas", "garden/christmas"), ("garden-flower", "garden/card-flowers"), ("workouts", "fitness/workouts"),
         ("garden-sheets", "garden/sheets"), ("kitchen-steps", "kitchen/steps"), ("kitchen-foods", "kitchen/foods"),
         ("garden-video", "garden/video")]
SPLIT = ["garden-sprites", "garden-sprite"]
log = open(pathlib.Path(__file__).with_name("tidy-ai-art.log"), "a")


def mv(a, b):
    """Move a to b (parent made); logs it; refuses to overwrite an existing target."""
    if not a.exists():
        print("skip (missing)", a); return
    if b.exists():
        print("STOP target exists", b); sys.exit(1)
    print("mv", a, b)
    if not DRY:
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(a), str(b))
        log.write(f"mv {a} {b}\n"); log.flush()


for a, b in MOVES:
    mv(WEB / a, WEB / b)
if (WEB / "audio").is_dir() and not (WEB / "audio/bbc").exists():      # audio/* -> audio/bbc/*
    mv(WEB / "audio", WEB / "audio-bbc-tmp")
    mv(WEB / "audio-bbc-tmp", WEB / "audio/bbc")
for a in SPLIT:
    mv(WEB / a, OLD / a)
left = sorted(p.name for p in WEB.iterdir() if p.is_dir())
print("Outcome: top-level folders now:", left)
