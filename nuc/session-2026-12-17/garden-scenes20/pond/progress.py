"""progress.py - Garden Live progress list (Jason 12-17: "maybe a progress and a completed and a placeholder").
Writes web/progress.json: every planned clip in render order with status done / making / queued, and the web file
to play when done. The order matches run_pond.sh (variants x tiles A, B, then the ivy) and the moments after it.
Usage: py -3 progress.py   (watch_pond.sh runs it after each new clip)
Outcome: written 2026-12-17.
"""
import json, pathlib, time

here = pathlib.Path(__file__).parent
web = here / "web" / "ivy-pond"
LABEL = {"calm": "Calm, bugs dotting", "breeze": "Breeze ripples", "sparkle": "Sun sparkle", "clouds": "Cloud reflections",
         "rain": "Rain rings", "wind": "Windy water"}
plan = [(f"{t}-{v}-s7", f"{LABEL[v]} ({'left' if t == 'A' else 'right'} water)", f"{t}-{v}-s7.mp4")
        for v in LABEL for t in "AB"]
plan += [("C-lilyturn-s7", "Turning ivy", "moment-ivy.mp4"),
         ("paint", "Painting frogs, alligator, turtle, winter snow", None),
         ("C-frogs-s7", "Frogs breathing, one jumps in", "moment-frogs.mp4"),
         ("C-turtle-s7", "Turtle surfacing", "moment-turtle.mp4"),
         ("B-gator-s7", "Alligator rises, long ripples (last)", "moment-gator.mp4")]
# 12-17 Jason "the background and map of each part and the number": where each clip sits on the 1536x832 picture
# (x, y, w, h) and its map letter; the page outlines these and plays a finished clip in place.
PART = {"A": ("A", "Left water", (384, 192, 512, 512)), "B": ("B", "Right water", (896, 192, 512, 512)),
        "C-lilyturn": ("L", "Ivy", (1280, 610, 160, 140)), "C-frogs": ("F", "Frogs", (1160, 585, 300, 110)),
        "C-turtle": ("T", "Turtle", (1105, 483, 110, 64)), "B-gator": ("G", "Alligator", (1010, 405, 220, 70))}
PLACE = {"C-lilyturn-s7": (1024, 320, 512, 512), "C-frogs-s7": (1024, 320, 512, 512),
         "C-turtle-s7": (1024, 320, 512, 512), "B-gator-s7": (896, 192, 512, 512)}   # where the clip itself goes


def part_of(key):
    """Map letter and clip box for one plan key; (None, None) for the paint step."""
    for k, (letter, _, _) in sorted(PART.items(), key=lambda kv: -len(kv[0])):   # "B-gator" before "B"
        if key.startswith(k + "-") or key == k:
            box = PLACE.get(key) or PART[k][2]
            return letter, box
    return None, None


def step_now():
    """'12/30' from the newest progress bar in the run logs (the clip on the GPU right now), else ''."""
    import re
    best = ("", 0)
    for log in ("run-pond-s7.log", "run-paint.log", "run-moments.log"):
        f = here / log
        if f.exists() and f.stat().st_mtime > best[1]:
            m = re.findall(r"(\d+)/(\d+) \[", f.read_text(errors="ignore")[-3000:])
            if m:
                best = (f"{m[-1][0]}/{m[-1][1]}", f.stat().st_mtime)
    return best[0]


items, making = [], False
def is_done(key):
    """True when that clip (or the paint step) has finished."""
    if key == "paint":
        return (here / "paint-frogs.png").exists() and (here / "snow-045.png").exists()
    return (here / f"{key}.mp4").exists()
last_done = max([i for i, (k, _, _) in enumerate(plan) if is_done(k)], default=-1)
for idx, (key, label, webf) in enumerate(plan):
    if is_done(key):
        st = "done"
    elif idx < last_done:
        st = "retry"          # a gap behind finished clips (e.g. killed when memory ran out): re-run at the end
    elif not making:
        st, making = "making", True
    else:
        st = "queued"
    letter, box = part_of(key)
    items.append({"key": key, "label": label, "status": st, "part": letter, "box": box,
                  "step": step_now() if st == "making" else "",
                  "src": f"ivy-pond/{webf}" if st == "done" and webf and (web / webf).exists() else None})
n = sum(i["status"] == "done" for i in items)
(here / "web" / "progress.json").write_text(json.dumps(
    {"done": n, "expect": len(items), "at": time.strftime("%H:%M"), "items": items,
     "parts": {v[0]: {"name": v[1], "box": v[2]} for v in PART.values()}, "w": 1536, "h": 832,
     "base": "ivy-pond/base.webp"}, indent=1))
print(f"Outcome: {n} of {len(items)} done")
