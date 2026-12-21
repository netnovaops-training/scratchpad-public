"""pick_videos.py - 3 videos per weather combo for the 360p loop clips (Jason 12-17: part 2, "Maybe 360 p").
Reads loops_queries*.txt + loops_raw*.txt (yt-dlp search results). Keeps videos 30 min or longer, never the same
video twice, skips ones whose title says AI-made. Output: videos.txt  (theme_season_time_wx_N|id|seconds|title)."""
import re, glob
combos, raw = [], {}
for qf, rf in (("loops_queries.txt", "loops_raw.txt"), ("loops_queries2.txt", "loops_raw2.txt")):
    combos += [l.split("|") for l in open(qf, encoding="utf-8").read().splitlines() if l.count("|") >= 4]
    cur = None
    for l in open(rf, encoding="utf-8", errors="replace"):
        l = l.rstrip("\n")
        if l.startswith("### "): cur = l[4:]; raw[cur] = []
        elif cur and l.count("|") >= 3:
            d, v, ch, t = l.split("|", 3)
            if d.isdigit(): raw[cur].append((int(d), v, t))
used, out = set(), []
for theme, season, time, wx, q in combos:
    n = 0
    for d, v, t in raw.get(q, []):
        if d < 1800 or v in used or re.search(r"(?<!No )\bAI\b|cicada", t): continue
        used.add(v); n += 1
        out.append(f"{theme}_{season}_{time}_{wx}_{n}|{v}|{d}|{t[:70]}")
        if n == 3: break
open("videos.txt", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print(len(out), "videos for", len(combos), "combos")
