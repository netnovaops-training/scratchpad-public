"""test_pending.py - proof for pending.py (the Jason-only /pending page, 2026-12-17). Self-contained; run INSIDE the
patched image:   docker run --rm --entrypoint python IMAGE test_pending.py
Fake people (example.invalid), temp folders, a fake auth service (app.level_for replaced). Checks: only the admin
gets anything (others, view-only, no identity, cross-site, missing X-Novashare = 404); the list shows only top-level
unsorted files (no notes, .part, dot entries, quarantine) and counts quarantine; per-file places follow the SENDER's
grants (mom: Paperless and her own shelf; not casey's shelf, not videos without a grant, not private); the file route
shows only safe types inline, downloads the rest, refuses names not in the list; Allow files into the chosen place
(+ sub-folder), removes the note, refuses bad folders and places the sender may not use; Erase moves into the 3-day
bin and purge keeps it 1 day, deletes it after 4; the log has no emails. Last line: ALL PASS / SOME FAILED.
"""
import json
import os
import pathlib
import sys
import tempfile
import time

T = pathlib.Path(tempfile.mkdtemp(prefix="pendingtest-"))
S = T / "srv"
TOML = f"""[brand]
name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["j@example.invalid"]
private = true
[person.shelves]
books = "/srv/books/jason"
[[person]]
id = "casey"
name = "Casey"
emails = ["z@example.invalid"]
[person.shelves]
books = "/srv/books/casey"
[[person]]
id = "mom"
name = "Mom"
emails = ["m@example.invalid"]
[person.shelves]
books = "/srv/books/mom"
"""
(T / "drop.toml").write_text(TOML)
U = S / "unsorted"
U.mkdir(parents=True)
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(U),
                  INTAKE_QUARANTINE=str(U / ".quarantine"), INTAKE_LOG=str(T / "intake.log"),
                  INTAKE_DEVICES_DB=str(T / "devices.db"), INTAKE_RELAY_DIR=str(T / "relay"), INTAKE_MAX_MB="64",
                  INTAKE_RESERVE_MB="1", PENDING_SWEEP="0")
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import dropconfig  # noqa: E402
import pending  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


# fake auth service: mom may add documents and books, has no video grant; casey has nothing
GRANTS = {("m@example.invalid", "paperless"): "full", ("m@example.invalid", "read"): "full"}
app.level_for = lambda email, g: GRANTS.get((email, g))
dropconfig.LIBRARIES["document"] = {"dest": "/srv/consume", "grant": "paperless"}   # rewritten to S below
_real = pending._choices
pending._choices = lambda: {k: {**v, "dest": str(S) + v["dest"][len("/srv"):]} for k, v in _real().items()}

C = TestClient(app.app, client=("127.0.0.1", 50000))
EMAIL = {"jason": "j@example.invalid", "casey": "z@example.invalid", "mom": "m@example.invalid"}


def H(who="jason", **over):
    h = {"X-Auth-Email": EMAIL.get(who, who), "X-Auth-Level": "full", "Sec-Fetch-Site": "same-origin", "X-Novashare": "1"}
    for k, v in over.items():
        k = k.replace("_", "-")
        if v is None:
            h.pop(k, None)
        else:
            h[k] = v
    return h


def put(name, data, person, uploader, why="UNSORTED: nothing to do with it"):
    (U / name).write_bytes(data)
    (U / (name + ".intake.json")).write_text(json.dumps(
        {"kind": "unknown", "person": person, "uploader": uploader, "why": why, "at": "2026-12-17 16:00:00"}))


put("mom-letter.pdf", b"%PDF-1.4 mom", "mom", "m@example.invalid")
put("casey-pic.png", b"\x89PNG fake", "casey", "z@example.invalid")
put("page.html", b"<script>alert(1)</script>", "jason", "j@example.invalid")
put("odd.xyz", b"???", "jason", "j@example.invalid")
(U / ".hidden.txt").write_text("x")
(U / "half.pdf.part").write_text("x")
(U / "intake.log").write_text("log")
(U / "intake.log.1").write_text("log")
(U / "intake.log.lock").write_text("")
(U / ".quarantine" / "abc").mkdir(parents=True)
(U / ".quarantine" / "abc" / "WHY.txt").write_text("infected")

# --- who
check("page: jason 200", C.get("/pending", headers=H(Sec_Fetch_Site=None, X_Novashare=None)).status_code == 200)
r = C.get("/pending", headers=H(Sec_Fetch_Site=None, X_Novashare=None))
check("page: strict CSP + no-store", "script-src 'self'" in r.headers.get("content-security-policy", "")
      and r.headers.get("cache-control") == "no-store")
check("page: mom 404", C.get("/pending", headers=H("mom")).status_code == 404)
check("page: no identity 404", C.get("/pending", headers=H(X_Auth_Email=None)).status_code == 404)
check("page: view-only 404", C.get("/pending", headers=H(X_Auth_Level="view")).status_code == 404)
check("static: mom 404", C.get("/pending/static/pending.js", headers=H("mom")).status_code == 404)
check("static: other name 404", C.get("/pending/static/app.py", headers=H()).status_code == 404)
check("list: no X-Novashare 404", C.get("/pending/api/list", headers=H(X_Novashare=None)).status_code == 404)
check("list: cross-site 404", C.get("/pending/api/list", headers=H(Sec_Fetch_Site="cross-site")).status_code == 404)
check("list: mom 404", C.get("/pending/api/list", headers=H("mom")).status_code == 404)

# --- list
d = C.get("/pending/api/list", headers=H()).json()
names = sorted(i["name"] for i in d["items"])
check("list: only the 4 real files", names == ["mom-letter.pdf", "odd.xyz", "page.html", "casey-pic.png"])
check("list: quarantine counted, not listed", d["quarantined"] == 1)
mom = next(i for i in d["items"] if i["name"] == "mom-letter.pdf")
check("list: mom may go to Paperless + her shelf", "document" in mom["allowed"] and "book:mom" in mom["allowed"])
check("list: mom not to casey's shelf / videos", not any(k in mom["allowed"] for k in ("book:casey", "video", "video-private")))
casey = next(i for i in d["items"] if i["name"] == "casey-pic.png")
check("list: casey (no grants) has no places", casey["allowed"] == [])
mine = next(i for i in d["items"] if i["name"] == "page.html")
check("list: my own file may go anywhere", "video-private" in mine["allowed"] and "book:casey" in mine["allowed"])

# --- file
r = C.get("/pending/api/file", params={"id": "casey-pic.png"}, headers=H(X_Novashare=None))
check("file: png inline + nosniff + sandbox", r.status_code == 200 and r.headers["content-type"] == "image/png"
      and r.headers.get("x-content-type-options") == "nosniff" and "sandbox" in r.headers["content-security-policy"]
      and r.headers["content-disposition"].startswith("inline"))
r = C.get("/pending/api/file", params={"id": "casey-pic.png", "dl": 1}, headers=H(X_Novashare=None))
check("file: dl=1 downloads", r.headers["content-disposition"].startswith("attachment"))
r = C.get("/pending/api/file", params={"id": "page.html"}, headers=H(X_Novashare=None))
check("file: html shown as text/plain", r.headers["content-type"].startswith("text/plain"))
r = C.get("/pending/api/file", params={"id": "odd.xyz"}, headers=H(X_Novashare=None))
check("file: unknown type downloads", r.headers["content-disposition"].startswith("attachment")
      and r.headers["content-type"] == "application/octet-stream")
check("file: path outside list 404", C.get("/pending/api/file", params={"id": "../../drop.toml"}, headers=H()).status_code == 404)
check("file: note not served 404", C.get("/pending/api/file", params={"id": "odd.xyz.intake.json"}, headers=H()).status_code == 404)
check("file: mom 404", C.get("/pending/api/file", params={"id": "casey-pic.png"}, headers=H("mom")).status_code == 404)

# --- allow
r = C.post("/pending/api/allow", headers=H(), json={"ids": ["mom-letter.pdf"], "to": "document", "folder": "../x"})
check("allow: bad folder 400", r.status_code == 400 and (U / "mom-letter.pdf").exists())
r = C.post("/pending/api/allow", headers=H(), json={"ids": ["mom-letter.pdf"], "to": "book:casey"})
check("allow: casey's shelf refused for mom's file", r.json()["skipped"] and (U / "mom-letter.pdf").exists())
r = C.post("/pending/api/allow", headers=H("mom"), json={"ids": ["mom-letter.pdf"], "to": "document"})
check("allow: mom herself 404", r.status_code == 404 and (U / "mom-letter.pdf").exists())
r = C.post("/pending/api/allow", headers=H(X_Novashare=None), json={"ids": ["mom-letter.pdf"], "to": "document"})
check("allow: no X-Novashare 404", r.status_code == 404)
r = C.post("/pending/api/allow", headers=H(), json={"ids": ["mom-letter.pdf"], "to": "document", "folder": "Mom 2026"})
check("allow: filed to Paperless/Mom 2026", r.status_code == 200 and (S / "consume" / "Mom 2026" / "mom-letter.pdf").exists()
      and not (U / "mom-letter.pdf").exists() and not (U / "mom-letter.pdf.intake.json").exists())
r = C.post("/pending/api/allow", headers=H(), json={"ids": ["odd.xyz"], "to": "video"})
check("allow: non-video refused for a video library", r.json()["skipped"] and (U / "odd.xyz").exists())
r = C.post("/pending/api/allow", headers=H(), json={"ids": ["odd.xyz"], "to": "nowhere"})
check("allow: unknown place 400", r.status_code == 400)

# --- erase + purge
r = C.post("/pending/api/erase", headers=H(), json={"ids": ["casey-pic.png", "not-there"]})
batch = list((U / ".erase").iterdir())
check("erase: moved into one batch with its note", r.status_code == 200 and len(batch) == 1
      and (batch[0] / "casey-pic.png").exists() and (batch[0] / "casey-pic.png.intake.json").exists())
check("erase: gone from the list", "casey-pic.png" not in [i["name"] for i in C.get("/pending/api/list", headers=H()).json()["items"]])
check("purge: kept after 1 day", pending.purge(time.time() + 86400) == 0 and batch[0].exists())
check("purge: deleted after 4 days", pending.purge(time.time() + 4 * 86400) == 1 and not batch[0].exists())
check("erase: mom 404", C.post("/pending/api/erase", headers=H("mom"), json={"ids": ["odd.xyz"]}).status_code == 404)

log = (T / "intake.log").read_text() if (T / "intake.log").exists() else ""
check("log: no emails", "@example.invalid" not in log)
print("ALL PASS" if not fails else f"SOME FAILED ({fails})")
sys.exit(1 if fails else 0)
