"""samples_test.py (12-22): sample wording must never reach a resume or letter. Compares every sample line with every line he uses, and checks that no builder reads the samples folder."""
import json, re, sys
from pathlib import Path
sq = lambda t: re.sub(r"[^a-z ]+", "", re.sub(r"\[.*?\]", "", t.lower())).split()   # noqa: E731
S = [l[11:] for p in Path("out/kbmd/samples").glob("*.md") for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("- [SAMPLE] ")]; L = json.loads(Path("data/library.json").read_text(encoding="utf-8")); B = json.loads(Path("data/letters-jason.json").read_text(encoding="utf-8")); bad = 0
mine = [b["t"] for j in L["jobs"] + L["projects"] for b in j["bullets"]] + [x for t in list(B["stories"].values()) + [v for g in B["groups"].values() for v in (g["summary"], g["open"])] for x in re.split(r"(?<=[.!?]) ", t)]
for s in S:
    for m in mine:
        a, b = set(sq(s)), set(sq(m)); r = len(a & b) / max(1, min(len(a), len(b)))
        if r > .75 and len(a) > 4: bad += 1; print("TOO CLOSE", s, "|", m)
for f in ("packs.py", "trends.py", "history.py", "lead_packs.py", "pd_asks.py", "interview.py", "evidence.py"):
    if re.search(r"samples/|[\"']samples[\"']", Path(f).read_text(encoding="utf-8")): bad += 1; print("READS SAMPLES", f)
print(len(S), "sample lines,", len(mine), "own lines, problems", bad); sys.exit(bool(bad))
