"""Jobs for the /home Workouts card picture (space theme, same look as session-2026-12-08/icons):
3 calm candidates + the 5 moods (text-to-image; imagine has no img2img, so the object words repeat).
Output jobs.json for garden-art/draw_batch.py style runner (out paths under fitness/)."""
import json
import sys

sys.path.insert(0, "D:/scratchpad/nuc/session-2026-12-08/icons")
from gen_moods import MOODS, MOOD_STYLE  # noqa: E402
from gen_icons import NEG, STYLE  # noqa: E402

OBJ = "a chrome dumbbell resting beside a red running shoe"
jobs = [{"out": f"fitness/fitness-{k}.webp", "prompt": STYLE.format(obj=OBJ), "negative": NEG,
         "width": 1024, "height": 1024, "out_max": 160, "seed": 1700 + k} for k in range(3)]
for m, (lead, bg) in MOODS.items():
    jobs.append({"out": f"fitness/fitness-{m}.webp", "prompt": MOOD_STYLE.format(lead=lead, obj=OBJ, bg=bg),
                 "negative": NEG, "width": 1024, "height": 1024, "out_max": 160, "seed": 1800})
json.dump(jobs, open("D:/scratchpad/nuc/session-2026-12-17/fitness-icon/jobs.json", "w"), indent=1)
print(len(jobs))
