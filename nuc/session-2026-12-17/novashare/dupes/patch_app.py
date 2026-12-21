"""Wire dupes.py into app.py (12-17): record every filed/duplicate file, include the router, healthz counters."""
import pathlib
p = pathlib.Path("app.py"); s = p.read_text()
R = [
 ('''    if verdict["dest"]:
        res = place(tmp, pathlib.Path(verdict["dest"]), name, digest, verdict)''',
  '''    import dupes                         # 12-17: fingerprint BEFORE filing (Paperless deletes what it takes in)
    fpinfo = dupes.prepare(tmp)
    if verdict["dest"]:
        res = place(tmp, pathlib.Path(verdict["dest"]), name, digest, verdict)'''),
 ('''    say(f"  {res['status']}: {res['path']}")
    return res
''',
  '''    say(f"  {res['status']}: {res['path']}")
    if res.get("status") in ("filed", "duplicate"):
        dupes.record(res["path"], fpinfo, digest)
    return res
'''),
 ('''            "held": scan.held_count()}''',
  '''            "held": scan.held_count(), "dupes": __import__("dupes").stats()}   # 12-17: known/skipped/bytes_saved'''),
 ('''app.include_router(resumable_router)''',
  '''app.include_router(resumable_router)
from dupes import router as dupes_router  # noqa: E402  (12-17: duplicate check before upload)
app.include_router(dupes_router)'''),
]
for a, b in R:
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)
p.write_text(s); print("app patched")
