"""Build the NAS shell script that swaps ORIGINAL files into the beets Library in place of the copies.

Run on the NUC in ~/music-sort: python3 swap_exec.py   (after swap_plan.py + swap_find.py)
Jason 2026-12-13 rule: keep originals, no copies, no duplicates; the better bitrate stays, YouTube wins a tie
(the YouTube files are his permanent offline versions, from MeTube); every other original goes to the hidden
Music/Originals-archive (.ndignore), never deleted. Candidates for one Library item have the SAME audio
(same payload key), so their bitrate ties and a YouTube original, when present, is the one that stays.
Per Library item L (beets copy) with originals O1..On:
  mv -n L  -> #recycle/library-copies-2026-12-13/<L>   (the copy itself; recoverable)
  mv -n O* -> L                                       (chosen original takes its place; DB path unchanged)
  mv -n Oi -> Originals-archive/<Oi path>             (the rest)
  if the 2nd move fails, the copy is put back.
Outputs: swap-run.sh (POSIX sh: ssh -p 850 root@NAS "sh -s" < swap-run.sh), swap-undo.tsv (from<TAB>to, undo in
reverse order), swap-youtube-ids.txt (beets item ids whose file is now a YouTube original, to mark).
Optional arg N: only the first N items (sample run).
"""
import collections
import shlex
import sys

N = "/volume1/Music"
RC = N + "/#recycle/library-copies-2026-12-13"
RA = N + "/Originals-archive"
q = shlex.quote
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 0


def nas(p):
    assert p.startswith("/music/"), p
    return N + p[len("/music"):]


def rows(p):
    with open(p, encoding="utf-8", errors="surrogateescape") as f:
        for l in f:
            r = l.rstrip("\n").split("\t")
            if len(r) == 3:
                yield r


def rank(p):
    """YouTube first (tie rule), then Jason's Music, then shortest path."""
    return ("/YouTube Music/" not in p, "Jason's Music" not in p, len(p))


ids, cands = {}, collections.defaultdict(list)
for iid, lp, o in rows("swap-plan.tsv"):
    ids.setdefault(lp, iid)
    cands[lp].append(o)
for _iid, lp, o in rows("swap-extra.tsv"):
    cands[lp].append(o)

used = set()
n = 0
try:   # items already swapped (e.g. the 20-item sample): their Library path now holds the original
    done = {l.strip() for l in open("swap-done.txt", encoding="utf-8", errors="surrogateescape")}
except FileNotFoundError:
    done = set()
with open("swap-run.sh", "w", encoding="utf-8", errors="surrogateescape") as sh, \
        open("swap-undo.tsv", "w", encoding="utf-8", errors="surrogateescape") as un, \
        open("swap-youtube-ids.txt", "w") as yt:
    sh.write(f"set -u\nfor d in {q(RC)} {q(RA)}; do mkdir -p \"$d\" && touch \"$d/.ndignore\"; done\n"
             "ok=0; bad=0; arc=0\n")
    for lp, iid in ids.items():
        cs = [c for c in sorted(set(cands[lp]), key=rank) if c not in used]
        if not cs or nas(lp) in done:
            used.update(cs)
            continue
        if LIMIT and n >= LIMIT:
            break
        n += 1
        used.update(cs)
        L, O, C = nas(lp), nas(cs[0]), RC + nas(lp)[len(N):]
        sh.write(f"mkdir -p {q(C.rsplit('/', 1)[0])} && mv -n {q(L)} {q(C)} && "
                 f"{{ mv -n {q(O)} {q(L)} && ok=$((ok+1)) || {{ mv -n {q(C)} {q(L)}; bad=$((bad+1)); }}; }} "
                 "|| bad=$((bad+1))\n")
        un.write(f"{C}\t{L}\n{L}\t{O}\n")
        if "/YouTube Music/" in cs[0]:
            yt.write(iid + "\n")
        for e in cs[1:]:
            E = nas(e)
            rel = E[len(N):].replace("/#recycle/", "/")
            A = RA + rel
            sh.write(f"mkdir -p {q(A.rsplit('/', 1)[0])} && mv -n {q(E)} {q(A)} && arc=$((arc+1))\n")
            un.write(f"{A}\t{E}\n")
    sh.write("echo swapped=$ok failed=$bad archived=$arc\n")
print("items", n)
