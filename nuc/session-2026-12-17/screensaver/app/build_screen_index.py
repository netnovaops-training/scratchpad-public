#!/usr/bin/env python3
"""build_screen_index.py - write /mnt/vault/media/screensaver/index.json for the /screen page (2026-12-17).
Lists: video loops (name = theme_season_time_wx_N.mp4), sound clips (*.opus), screensaver art (ai-art set) and
the radio stations (stations.json next to this file's output). Run after new clips land; nightly cron 03:27."""
import json, pathlib, time
ROOT = pathlib.Path("/mnt/vault/media/screensaver")
ART = pathlib.Path("/mnt/vault/media/ai-art/web/screensaver")
vids = []
for f in sorted((ROOT / "video").glob("*.mp4")):
    p = f.stem.split("_")
    if len(p) == 5: vids.append({"f": f.name, "theme": p[0], "season": p[1], "time": p[2], "wx": p[3]})
idx = {"built": time.strftime("%Y-%m-%d %H:%M"), "videos": vids,
       "sounds": sorted(f.stem for f in (ROOT / "sounds").glob("*.opus")),
       "art": sorted(f.name for f in ART.glob("*.webp")),
       "stations": json.load(open(ROOT / "stations.json"))}
tmp = ROOT / "index.json.tmp"; tmp.write_text(json.dumps(idx, separators=(",", ":"))); tmp.replace(ROOT / "index.json")
print(len(vids), "videos,", len(idx["sounds"]), "sounds,", len(idx["art"]), "art,", sum(map(len, idx["stations"].values())), "stations")
