"""reconcile.py (2026-12-09, music ticket B2a; Jason: "one-case folders").
Synology Drive syncs the Music share to a Windows PC (case-insensitive) and renames names that differ only
in capitals to "<name>_ADMIN_<date>_Conflict". That broke 154 beets paths and left ~1,105 untracked files.
Runs INSIDE the music-sort image (beets API), with /music and /config mounted:
  canon  -> /config/canon.json: one spelling per lower-cased artist/albumartist/album/title (the most used one)
  relink -> each DB row whose file is missing is pointed at the conflict-renamed file with the same path once
            the _Conflict tag is removed, compared case-insensitively (one file per row)
  orphans-> /config/orphans.list: audio files in Library that no DB row points to (imported next, -A, move)
Prints counts only."""
import json, os, re, sys
from collections import Counter, defaultdict
from beets.library import Library
lib = Library("/config/library.db", "/music/Library")
CON = re.compile(r"_ADMIN_[A-Za-z]{3}-\d\d-\d{6}-\d{4}_Conflict")
AUD = (".mp3", ".flac", ".m4a")
step = sys.argv[1]
if step == "canon":
    m = {k: defaultdict(Counter) for k in ("artist", "albumartist", "album", "title")}
    for it in lib.items():
        for k in m:
            v = getattr(it, k) or ""
            if v: m[k][v.lower()][v] += 1
    out = {k: {low: c.most_common(1)[0][0] for low, c in d.items() if len(c) > 1} for k, d in m.items()}
    json.dump(out, open("/config/canon.json", "w"), ensure_ascii=False)
    print("canon spellings merged:", {k: len(v) for k, v in out.items()})
elif step in ("relink", "orphans"):
    files = []
    for d, _, fs in os.walk("/music/Library"):
        files += [os.path.join(d, f) for f in fs if f.lower().endswith(AUD)]
    claimed = {os.fsdecode(it.path) for it in lib.items()}
    if step == "relink":
        free = defaultdict(list)
        for f in files:
            if f not in claimed: free[CON.sub("", f).lower()].append(f)
        fixed = left = 0
        for it in lib.items():
            p = os.fsdecode(it.path)
            if os.path.exists(p): continue
            c = free.get(p.lower())
            if c:
                it.path = os.fsencode(c.pop(0)); it.store(); fixed += 1
            else: left += 1
        print("relinked", fixed, "still missing", left)
    else:
        orph = [f for f in files if f not in claimed]
        open("/config/orphans.list", "w").write("".join(f + "\n" for f in orph))
        print("orphans", len(orph))
