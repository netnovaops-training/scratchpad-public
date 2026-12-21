"""test_photos.py - proof for photos.py (Jason-only /photos, 2026-12-18) and the photo route in classify.py.
Run INSIDE the patched image:   docker run --rm --entrypoint python IMAGE test_photos.py
Fake people (example.invalid), temp folders. Checks: only the admin gets anything (others, view-only, no identity,
cross-site, missing X-Novashare = 404); the list shows pictures under <sender>/ only (no dot folders, notes, other
types), tagged by the first folder; ids not in the list are refused (traversal); thumb + file work, file is nosniff +
sandbox and downloads non-images; a zip unpacks flat (a ../ member cannot escape) and goes to the trash; a RAW with a
big embedded JPEG becomes .webp and the RAW goes to the trash; delete -> trash, purge keeps it 29 days, deletes at 31;
move -> projects/<name>/<sender>/ with its note, bad names refused; classify: camera zip and Takeout zip = photo,
comic zip = comic, a .nef = photo, a photo with no text = photo filed to /srv/photos/<person>. Last: ALL PASS / SOME FAILED.
"""
import io
import json
import os
import pathlib
import sys
import tempfile
import time
import zipfile

T = pathlib.Path(tempfile.mkdtemp(prefix="photostest-"))
P, PR = T / "photos", T / "projects"
(T / "drop.toml").write_text("""[brand]
name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["j@example.invalid"]
[[person]]
id = "mom"
name = "Mom"
emails = ["m@example.invalid"]
""")
(T / "u").mkdir()
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "u"),
                  INTAKE_QUARANTINE=str(T / "u" / ".quarantine"), INTAKE_LOG=str(T / "intake.log"),
                  INTAKE_DEVICES_DB=str(T / "devices.db"), INTAKE_RELAY_DIR=str(T / "relay"), INTAKE_MAX_MB="64",
                  INTAKE_RESERVE_MB="1", PENDING_SWEEP="0", PHOTOS_SWEEP="0", INTAKE_PHOTOS=str(P),
                  INTAKE_PROJECTS=str(PR), INTAKE_VISION="0")
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import classify  # noqa: E402
import photos  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


def jpg(w=64, h=48, color=(200, 80, 40)):
    b = io.BytesIO(); Image.new("RGB", (w, h), color).save(b, "JPEG"); return b.getvalue()


C = TestClient(app.app, client=("127.0.0.1", 50000))
EMAIL = {"jason": "j@example.invalid", "mom": "m@example.invalid"}


def H(who="jason", **over):
    h = {"X-Auth-Email": EMAIL.get(who, who), "X-Auth-Level": "full", "Sec-Fetch-Site": "same-origin", "X-Novashare": "1"}
    for k, v in over.items():
        k = k.replace("_", "-")
        h.pop(k, None) if v is None else h.__setitem__(k, v)
    return h


(P / "mom" / "trip").mkdir(parents=True)
(P / "jason").mkdir(parents=True)
(P / "mom" / "trip" / "a.jpg").write_bytes(jpg())
(P / "mom" / "trip" / "a.jpg.intake.json").write_text(json.dumps({"person": "mom"}))
(P / "jason" / "b.png").write_bytes(jpg())
(P / "jason" / "notes.txt").write_text("not a photo")
(P / "loose.jpg").write_bytes(jpg())                      # no sender folder: not listed
(P / ".thumbs").mkdir()
(P / ".thumbs" / "x.jpg").write_bytes(jpg())
(T / "secret.jpg").write_bytes(jpg())

# --- who
NOH = dict(Sec_Fetch_Site=None, X_Novashare=None)
check("page: jason 200", C.get("/photos", headers=H(**NOH)).status_code == 200)
r = C.get("/photos", headers=H(**NOH))
check("page: strict CSP + no-store", "script-src 'self'" in r.headers.get("content-security-policy", "")
      and r.headers.get("cache-control") == "no-store")
check("page: mom 404", C.get("/photos", headers=H("mom", **NOH)).status_code == 404)
check("page: no identity 404", C.get("/photos", headers=H(X_Auth_Email=None, **NOH)).status_code == 404)
check("page: view-only 404", C.get("/photos", headers=H(X_Auth_Level="view", **NOH)).status_code == 404)
check("static: js 200", C.get("/photos/static/photos.js", headers=H(**NOH)).status_code == 200)
check("static: other name 404", C.get("/photos/static/photos.py", headers=H(**NOH)).status_code == 404)
check("list: no X-Novashare 404", C.get("/photos/api/list", headers=H(X_Novashare=None)).status_code == 404)
check("list: cross-site 404", C.get("/photos/api/list", headers=H(Sec_Fetch_Site="cross-site")).status_code == 404)
check("list: mom 404", C.get("/photos/api/list", headers=H("mom")).status_code == 404)

# --- list
d = C.get("/photos/api/list", headers=H()).json()
ids = sorted(i["id"] for i in d["items"])
check("list: only sender-folder pictures", ids == ["jason/b.png", "mom/trip/a.jpg"])
check("list: tag = sender", {i["id"]: i["from"] for i in d["items"]}["mom/trip/a.jpg"] == "mom")
check("list: senders", [s["id"] for s in d["senders"]] == ["jason", "mom"])

# --- thumb / file
r = C.get("/photos/api/thumb", params={"id": "mom/trip/a.jpg"}, headers=H(**NOH))
check("thumb: webp", r.status_code == 200 and r.headers["content-type"] == "image/webp")
r = C.get("/photos/api/file", params={"id": "jason/b.png"}, headers=H(**NOH))
check("file: inline image, nosniff + sandbox", r.status_code == 200 and r.headers["x-content-type-options"] == "nosniff"
      and "sandbox" in r.headers["content-security-policy"])
for bad in ("../secret.jpg", "mom/../../secret.jpg", str(T / "secret.jpg"), ".thumbs/x.jpg", "loose.jpg", "jason/notes.txt"):
    check(f"file: refused {bad!r}", C.get("/photos/api/file", params={"id": bad}, headers=H(**NOH)).status_code == 404)
check("file: mom 404", C.get("/photos/api/file", params={"id": "jason/b.png"}, headers=H("mom", **NOH)).status_code == 404)

# --- zip + raw tidy
z = P / "jason" / "Takeout 1.zip"
with zipfile.ZipFile(z, "w") as zf:
    zf.writestr("Takeout/Photos/DSC_0001.jpg", jpg())
    zf.writestr("../../escape.jpg", jpg())
    zf.writestr("Takeout/readme.html", "<script>x</script>")
big = jpg(1600, 1200, (30, 120, 60))
(P / "jason" / "DSC_0002.NEF").write_bytes(b"II*\x00" + b"\x00" * 64 + jpg(160, 120) + b"\x00" * 32 + big + b"\x00" * 16)
photos.tidy()
names = sorted(str(p.relative_to(P)).replace(os.sep, "/") for p in P.rglob("*") if p.is_file() and ".trash" not in p.parts
               and ".thumbs" not in p.parts)
check("zip: unpacked flat", "jason/Takeout 1/DSC_0001.jpg" in names and "jason/Takeout 1/escape.jpg" in names)
check("zip: no escape, no html", not (T / "escape.jpg").exists() and not any(n.endswith(".html") for n in names))
check("zip: zip moved to trash", not z.exists() and any(p.name == "Takeout 1.zip" for p in (P / ".trash").rglob("*")))
check("raw: webp made from the big preview", "jason/DSC_0002.webp" in names
      and Image.open(P / "jason" / "DSC_0002.webp").size == (1600, 1200))
check("raw: raw moved to trash", not (P / "jason" / "DSC_0002.NEF").exists())

# --- delete + purge
r = C.post("/photos/api/delete", json={"ids": ["jason/b.png", "../secret.jpg"]}, headers=H())
check("delete: only listed ids", r.status_code == 200 and [x["id"] for x in r.json()["done"]] == ["jason/b.png"])
check("delete: in trash", not (P / "jason" / "b.png").exists() and any(p.name == "b.png" for p in (P / ".trash").rglob("*")))
check("delete: mom 404", C.post("/photos/api/delete", json={"ids": ["mom/trip/a.jpg"]}, headers=H("mom")).status_code == 404)
now = time.time()
check("purge: kept at 29 days", photos.purge(now + 29 * 86400) == 0)
check("purge: gone at 31 days", photos.purge(now + 31 * 86400) >= 1)

# --- move
for bad in ("../x", "", ".hidden", "a/b"):
    check(f"move: refused project {bad!r}",
          C.post("/photos/api/move", json={"ids": ["mom/trip/a.jpg"], "project": bad}, headers=H()).status_code == 400)
r = C.post("/photos/api/move", json={"ids": ["mom/trip/a.jpg"], "project": "Pond scene"}, headers=H())
check("move: into project/sender with note", r.status_code == 200 and (PR / "Pond scene" / "mom" / "a.jpg").is_file()
      and (PR / "Pond scene" / "mom" / "a.jpg.intake.json").is_file() and not (P / "mom" / "trip" / "a.jpg").exists())
check("list: projects", C.get("/photos/api/list", headers=H()).json()["projects"] == ["Pond scene"])

# --- classify
def cz(name, members):
    p = T / name
    with zipfile.ZipFile(p, "w") as zf:
        for m in members:
            zf.writestr(m, jpg())
    return classify.classify(str(p), name, None, "jason")


check("classify: camera zip = photo", cz("x.zip", [f"DSC_{i:04}.jpg" for i in range(10)])["kind"] == "photo")
check("classify: takeout zip = photo", cz("takeout-1-001.zip", [f"{i}.jpg" for i in range(10)])["kind"] == "photo")
check("classify: comic zip = comic", cz("vol1.zip", [f"page{i:03}.jpg" for i in range(10)])["kind"] == "comic")
(T / "c.nef").write_bytes(b"II*\x00raw")
v = classify.classify(str(T / "c.nef"), "c.nef", None, "mom")
check("classify: .nef = photo in mom's folder", v["kind"] == "photo" and v["dest"] == "/srv/photos/mom")
classify.ocr = lambda path, limit=6000: ""
(T / "pic.jpg").write_bytes(jpg())
v = classify.classify(str(T / "pic.jpg"), "pic.jpg", None, "jason")
check("classify: textless photo = photo", v["kind"] == "photo" and v["dest"] == "/srv/photos/jason")
check("classify: photo needs no grant", "photo" not in classify.GRANT_FOR_KIND)
log = (T / "intake.log").read_text() if (T / "intake.log").exists() else ""
check("log: no emails", "@example.invalid" not in log)
print("ALL PASS" if not fails else f"SOME FAILED ({fails})")
