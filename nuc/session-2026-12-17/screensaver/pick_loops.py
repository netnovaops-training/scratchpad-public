"""Pick 2 loops per weather query (>=50 min) from loops_raw.txt; print a markdown table."""
import sys
q = [l.split("|") for l in open("loops_queries.txt", encoding="utf-8").read().splitlines() if l.count("|") >= 4]
blocks, cur = {}, None
for l in open("loops_raw.txt", encoding="utf-8", errors="replace"):
    l = l.rstrip("\n")
    if l.startswith("### "): cur = l[4:]; blocks[cur] = []
    elif cur and l.count("|") >= 3:
        d, vid, ch, t = l.split("|", 3)
        if d.isdigit() and int(d) >= 3000: blocks[cur].append((int(d), vid, ch, t))
for theme, season, time, wx, query in q:
    hits = blocks.get(query, [])
    picks = " / ".join(f"[{t[:55]}](https://youtu.be/{v}) {d//3600}h{d%3600//60:02d}" for d, v, ch, t in hits[:5]) or "none found"
    print(f"| {len(hits)} | {theme} | {season} | {time} | {wx} | {picks} |")
