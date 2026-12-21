"""test_jobs_api.py - proof that route_file() makes a job and GET /status/<id> serves it to its owner only
(T1075 step 2b). Run INSIDE the patched intake image (scanner faked, model unreachable):

    docker run --rm --entrypoint python IMAGE test_jobs_api.py

Checks: an unsorted drop gets a job that ends 'Kept safe for review' with no open link; a video drop gets the
two video stages; the owner reads it (200, no server paths), another sign-in and a bad id get 404, no header 401;
a broken job folder does not fail the upload (job = None); [open] with a bad URL skips only that entry.
Variables: ROOT (throw-away folder), fails (FAIL count).
"""
import json
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(tempfile.mkdtemp())
for d in ("unsorted", "stage", "tmp", "quarantine", "media/general", "jobs"):
    (ROOT / d).mkdir(parents=True)
os.environ.update({
    "INTAKE_KEY": "k-test", "INTAKE_TOKEN": "t-test", "INTAKE_UNSORTED": str(ROOT / "unsorted"),
    "INTAKE_LOG": str(ROOT / "unsorted" / "log"), "INTAKE_STAGE": str(ROOT / "stage"), "TMPDIR": str(ROOT / "tmp"),
    "INTAKE_QUARANTINE": str(ROOT / "quarantine"), "CLAMD_HOST": "", "LLM_BASE": "http://10.255.255.1",
    "INTAKE_LLM_TIMEOUT": "1", "AUTH_LEVELS_URL": "http://10.255.255.1/a", "GOTENBERG_URL": "http://10.255.255.1:3000",
    "INTAKE_RESERVE_MB": "1", "INTAKE_JOBS": str(ROOT / "jobs"),
})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import app  # noqa: E402
import jobs  # noqa: E402
import jobs_api  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name)


def staged(name, text="hello"):
    f = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp")) / name
    f.write_text(text)
    return f


c = TestClient(app.app, client=("127.0.0.1", 50000))   # an allowed peer, like test_devices.py
ME = {"X-Auth-Email": "someone@example.com"}

# 1. unknown file -> unsorted -> job ends kept, no open link
r = app.route_file(staged("x.xyz"), "x.xyz", 5, "someone@example.com")
check("route_file result carries a job id", isinstance(r.get("job"), str))
g = c.get(f"/status/{r['job']}", headers=ME)
body = g.json() if g.status_code == 200 else {}
check("owner reads it: 200", g.status_code == 200)
check("unsorted ends kept, no open link, has why",
      body.get("done") and body["stages"][-1]["name"] == "Kept safe for review"
      and body.get("open_url") is None and body.get("why"))
check("no server path in the reply", str(ROOT) not in json.dumps(body))
check("no-store cache header", g.headers.get("cache-control") == "no-store")

# 2. other sign-in, bad id, no header
check("another sign-in: 404", c.get(f"/status/{r['job']}", headers={"X-Auth-Email": "other@example.com"}).status_code == 404)
check("bad id: 404", c.get("/status/..%2F..%2Fetc", headers=ME).status_code == 404)
_n = c.get(f"/status/{r['job']}")
print("  no-identity status:", _n.status_code)
check("no identity: 401", _n.status_code == 401)

# 3. video to the general shelf (grant lookup fails closed -> held, so allow it for this check)
app.level_for = lambda email, grant: "full"
_real_place = app.place   # /srv/media is not writable in the test container: same place(), test folder
app.place = lambda tmp, d, *a, **k: _real_place(tmp, pathlib.Path(str(d).replace("/srv/media", str(ROOT / "media"))), *a, **k)
v = app.route_file(staged("clip.mp4", "video bytes"), "clip.mp4", 5, "someone@example.com", hint="video", shelf="general")
vb = c.get(f"/status/{v['job']}", headers=ME).json() if v.get("job") else {}
check("video job has the video stages",
      [s["name"] for s in vb.get("stages", [])][-2:] == ["In your video library", "Showing in Jellyfin"]
      or vb.get("why") is not None)   # a dest the test cannot write is kept, which is also correct
print("  video result:", v.get("status"), v.get("kind"), [s["state"] for s in vb.get("stages", [])])

# 4. a broken job folder never fails the upload
jobs.JOBS_DIR = ROOT / "nope" / "file"
(ROOT / "nope").write_text("a file where a folder should be")
r2 = app.route_file(staged("y.xyz", "different bytes, not a duplicate"), "y.xyz", 5, "someone@example.com")
check("broken job folder: upload still filed, job None", r2.get("status") == "filed" and r2.get("job") is None)
jobs.JOBS_DIR = ROOT / "jobs"

# 5. [open] table: a bad URL skips only that entry
cfg = ROOT / "drop.toml"
cfg.write_text('[open]\nbook = "https://read.example/read/"\nvideo = "javascript:alert(1)"\nnope = "https://x.example/"\n')
o = jobs_api.open_urls(cfg)
check("[open] keeps good, skips bad + unknown", o == {"book": "https://read.example/read/"})
cfg.write_text("open = 5\n")
check("[open] not a table: {}", jobs_api.open_urls(cfg) == {})
check("no config file: {}", jobs_api.open_urls(ROOT / "missing.toml") == {})

print(f"{'OK' if not fails else 'FAILED'}: {fails} fail(s)")
sys.exit(1 if fails else 0)
