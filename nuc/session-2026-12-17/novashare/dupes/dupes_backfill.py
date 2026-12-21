"""One-off (re-runnable) fill of dupes.db from the libraries already on disk, NEWEST FIRST (Jason 12-17: "a set of
prehashed files especially newer ones"). Files up to 64 MiB get their full sha256 (exact matches); bigger ones only
the 3 MiB sample (the phone asks). Skips paths already known, hidden files and .intake.json notes. Paperless keeps its
own copies outside these folders, so documents filed BEFORE 12-17 are not here (new ones are recorded at filing).
Run inside the intake container:  nice -n 19 python dupes_backfill.py  (prints one progress line per 500 files)."""
import hashlib, os, pathlib, sys, time
sys.path.insert(0, "/app")
import dupes  # noqa: E402
from contextlib import closing  # noqa: E402
ROOTS = [r for r in os.environ.get("BACKFILL_ROOTS", "/srv/books,/srv/media/general,/srv/media/private,/srv/unsorted,/srv/manga").split(",") if r]
files = []
for root in ROOTS:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith(".")]
        for n in fn:
            if n.startswith(".") or n.endswith(".intake.json") or n.endswith(".part"):
                continue
            p = os.path.join(dp, n)
            try:
                files.append((os.stat(p).st_mtime, p))
            except OSError:
                pass
files.sort(reverse=True)
with closing(dupes._db()) as c:
    known = {r[0] for r in c.execute("SELECT path FROM seen")}
done = skipped = 0
t0 = time.time()
for i, (_, p) in enumerate(files, 1):
    if p in known:
        skipped += 1
        continue
    path = pathlib.Path(p)
    info = dupes.prepare(path)
    full = None
    if info and info[0] <= dupes.SMALL:
        try:
            h = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            full = h.hexdigest()
        except OSError:
            info = None
    dupes.record(path, info, full)
    done += 1
    if i % 500 == 0:
        print(f"{i}/{len(files)} recorded={done} known={skipped} {time.time() - t0:.0f}s", flush=True)
print(f"DONE {len(files)} files: recorded={done} already known={skipped} in {time.time() - t0:.0f}s", flush=True)
