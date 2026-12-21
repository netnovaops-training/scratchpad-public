"""patch_app_v2.py - T1075 step 3: add the /v2 one-flow page router to a COPY of intake/app.py (never the live file).

    python3 patch_app_v2.py <path-to-copy-of-app.py>

Run AFTER patch_app_jobs.py (it needs `app.include_router(jobs_api.router)` as its anchor). One exact-text edit;
the anchor must appear exactly once or the script stops and changes nothing. Running it twice stops too (the
new line would already be there), so it is safe to repeat.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
old = "app.include_router(jobs_api.router)\n"
new = (old + "import portal_v2  # noqa: E402  T1075 step 3: the one-flow page at /v2 (old page stays at /)\n"
       "app.include_router(portal_v2.router)\n")
if "portal_v2.router" in s:
    sys.exit("already patched, nothing changed")
if s.count(old) != 1:
    sys.exit(f"anchor found {s.count(old)} times, nothing changed (run patch_app_jobs.py first)")
p.write_text(s.replace(old, new), encoding="utf-8")
print("patched", p)
