"""After swap-run.sh: write beets' cleaned tags into every swapped-in original and mark the YouTube ones.

Run in the beets container: python /config/swap_write.py swap-undo-full.tsv swap-youtube-ids-full.txt
For each Library path that received an original (undo rows "copy -> Library path"): item.try_write().
YouTube originals (Jason 2026-12-13: keep them, note they are from YouTube; MeTube = his permanent offline copies):
flexible field source=youtube and comments "Source: YouTube Music (offline copy)". Prints counts only.
"""
import sys

from beets import config

config.set_file("/config/config-move.yaml")
from beets.library import Library  # noqa: E402

undo, ytf = sys.argv[1], sys.argv[2]
lib = Library("/config/library.db", "/music/Library")
want = set()
for l in open(f"/config/{undo}", encoding="utf-8", errors="surrogateescape"):
    a, b = l.rstrip("\n").split("\t")
    if b.startswith("/volume1/Music/Library/") and "/#recycle/" in a:
        want.add(b[len("/volume1/Music/Library/"):].encode("utf-8", "surrogateescape"))
yt = {int(x) for x in open(f"/config/{ytf}") if x.strip()}
ids = [i for i, p in lib._connection().execute("select id, path from items")
       if (p if isinstance(p, bytes) else p.encode("utf-8", "surrogateescape")) in want]
ok = fail = marked = 0
for n, i in enumerate(ids, 1):
    it = lib.get_item(i)
    if i in yt:
        it["source"] = "youtube"
        it.comments = "Source: YouTube Music (offline copy)"
        it.store()
        marked += 1
    try:
        it.write()
        ok += 1
    except Exception:
        fail += 1
    if n % 1000 == 0:
        print(n, flush=True)
print(f"items {len(ids)} written {ok} failed {fail} youtube-marked {marked}")
