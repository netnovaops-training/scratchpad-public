"""Build a NAS move script (POSIX sh) that retires originals proven to have a copy in Music/Library.

Run on the NUC in ~/music-sort: python3 music_retire_move.py <plan.tsv> <tag>
Reads "proven" rows (status, /music/<rel>, library copy) from a music_retire_plan.py output and writes
retire-move-<tag>.sh (mv -n into /volume1/Music/#recycle/naming-retire-2026-12-13/<rel>, .ndignore first so
Navidrome does not follow the files) and retire-undo-<tag>.tsv (dest, src).
Run the script with: ssh -p 850 root@192.168.1.68 "sh -s" < retire-move-<tag>.sh
Outcome 2026-12-13 part1: 1279 rows, moved=1279 failed=0.
"""
import shlex
import sys

R = "/volume1/Music/#recycle/naming-retire-2026-12-13"
plan, tag = sys.argv[1], sys.argv[2]
rows = [l.rstrip("\n").split("\t") for l in open(plan, encoding="utf-8", errors="surrogateescape")]
rows = [r for r in rows if r[0] == "proven"]
q = shlex.quote
with open(f"retire-move-{tag}.sh", "w", encoding="utf-8", errors="surrogateescape") as f, \
        open(f"retire-undo-{tag}.tsv", "w", encoding="utf-8", errors="surrogateescape") as u:
    f.write(f"set -u\nmkdir -p {q(R)} && touch {q(R)}/.ndignore\nok=0; bad=0\n")
    for _, src, _copy in rows:
        rel = src[len("/music/"):]
        a, b = "/volume1/Music/" + rel, R + "/" + rel
        f.write(f"mkdir -p {q(b.rsplit('/', 1)[0])} && mv -n {q(a)} {q(b)} && [ ! -e {q(a)} ] "
                "&& ok=$((ok+1)) || bad=$((bad+1))\n")
        u.write(b + "\t" + a + "\n")
    f.write("echo moved=$ok failed=$bad\n")
print(len(rows))
