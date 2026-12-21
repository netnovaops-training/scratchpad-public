"""test_capture.py - proof for capture.py + the share.process() split (T1066, 2026-11-28). Run INSIDE the patched image:

    docker run --rm --entrypoint python IMAGE test_capture.py

Fakes: Gotenberg (prints any HTML to a fake PDF) and qBittorrent in this process; share._file is wrapped to record
what reaches the filing step (classify/place have their own tests). Checks: key minting / listing / revoking is
same-origin + full access; the key is stored hashed; no key / wrong key / revoked key -> 401 and nothing filed;
a SingleFile-style upload (field "file" + "url", Bearer key, Origin chrome-extension://) -> 200 JSON with CORS for
that origin, the page printed to PDF and filed as PDF (the link NOT fetched by the server); a plain file filed as it
is; a magnet link -> qBittorrent; the same content twice -> "Already saved", filed once; the per-hour cap; a web
page Origin gets no CORS and its preflight is refused; the gatekeeper lets /capture through without X-Auth-Level
but still demands Caddy's service key from other peers; /share still works through share.process(); the setup
page and sendto.ps1 need sign-in and the script holds no key; the log never holds a key or a link.
Last line: "ALL PASS" or "SOME FAILED".
"""
import http.server
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import threading

posted = []


class Fake(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        posted.append((self.path, body))
        if self.path.startswith("/forms/chromium/convert/html"):
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.end_headers()
            self.wfile.write(b"%PDF-1.4 fake")
            return
        if self.path == "/api/v2/auth/login":
            self.send_response(200)
            self.send_header("Set-Cookie", "SID=abc; path=/")
            self.end_headers()
            self.wfile.write(b"Ok.")
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Ok.")

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
FAKE = f"http://127.0.0.1:{srv.server_port}"
T = pathlib.Path(tempfile.mkdtemp())
(T / "drop.toml").write_text("""
[[person]]
id = "jason"
name = "Jason"
emails = ["j@example.invalid"]
[[person]]
id = "casey"
name = "Casey"
emails = ["z@example.invalid"]
""")
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "unsorted"),
                  INTAKE_LOG=str(T / "intake.log"), INTAKE_CAPTURE_DB=str(T / "capture.db"), INTAKE_MAGNET_DB=str(T / "m.db"),
                  INTAKE_CAPTURE_PER_HOUR="8", INTAKE_ADMIN="jason", GOTENBERG_URL=FAKE, GOTENBERG_HTML_URL=FAKE,
                  QBIT_URL=FAKE, QBIT_USER="jason", QBIT_PASS="right", PENDING_ROOT=str(T / "pending"))
for k in ("LLM_BASE", "AUTH_LEVELS_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import capture  # noqa: E402
import share  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

filed = []


async def fake_file(path, name, email, details=None, **kw):
    filed.append((name, path.read_bytes()[:20], email))
    return {"name": name, "status": "filed", "kind": "document", "dest": "paperless"}


share._file = fake_file
C = TestClient(app.app, client=("127.0.0.1", 50000))
OUT = TestClient(app.app, client=("10.0.0.9", 50000))     # a peer that is not allowed (must fail closed)
EMAIL = {"jason": "j@example.invalid", "casey": "z@example.invalid"}
fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


def S(who="jason", site="same-origin", level="full"):
    return {"X-Auth-Email": EMAIL.get(who, who), "X-Auth-Level": level, "Sec-Fetch-Site": site, "X-Novashare": "1"}


def mint(who="jason", label="Desk"):
    r = C.post("/capture/api/keys", headers=S(who), json={"label": label})
    return r.json().get("key") if r.status_code == 200 else None


EXT = "chrome-extension://mpiodijhokgodhhofbcjdecpffjipkle"


def cap(key, files=None, data=None, origin=EXT):
    h = {"Accept": "application/json", "Origin": origin}
    if key is not None:
        h["Authorization"] = "Bearer " + key
    return C.post("/capture", headers=h, files=files, data=data or {})


# --- keys
check("mint refused cross-site", C.post("/capture/api/keys", headers=S(site="cross-site"), json={}).status_code == 403)
check("mint refused for view-only", C.post("/capture/api/keys", headers=S(level="view"), json={}).status_code == 403)
kj = mint()
check("mint works, ns_ key", bool(kj) and capture.KEY_RE.fullmatch(kj) is not None)
db = sqlite3.connect(T / "capture.db")
check("only the hash is stored", db.execute("SELECT COUNT(*) FROM capture_keys WHERE key_hash=?", (capture._hash(kj),)).fetchone()[0] == 1
      and db.execute("SELECT COUNT(*) FROM capture_keys WHERE key_hash=?", (kj,)).fetchone()[0] == 0)
lst = C.get("/capture/api/keys", headers=S()).json()["keys"]
check("list shows label, never the key", lst and lst[0]["label"] == "Desk" and kj not in json.dumps(lst))

# --- refused keys file nothing
n0 = len(filed)
check("no key -> 401", cap(None, data={"url": "https://example.invalid/a"}).status_code == 401)
check("made-up key -> 401", cap("ns_" + "A" * 43, data={"url": "https://example.invalid/a"}).status_code == 401)
check("nothing filed by refused calls", len(filed) == n0)

# --- SingleFile-style page capture
page = b"<!doctype html><title>Bank statement view</title><p>signed-in content</p>"
r = cap(kj, files={"file": ("Bank statement.html", page, "text/html")}, data={"url": "https://bank.example.invalid/acct"})
check("page capture -> 200 JSON ok", r.status_code == 200 and r.json().get("ok") is True)
check("CORS answer for the extension origin", r.headers.get("access-control-allow-origin") == EXT)
check("page printed to PDF by Gotenberg, filed as .pdf", filed and filed[-1][0].endswith(".pdf") and filed[-1][1].startswith(b"%PDF")
      and any(p.startswith("/forms/chromium/convert/html") for p, _ in posted))
check("the PDF is named from the page title", filed[-1][0].lower().startswith("bank"))
check("the server did NOT fetch the link itself", not any(b"bank.example.invalid" in b and "convert/url" in p for p, b in posted))

# --- a plain file
r = cap(kj, files={"file": ("photo.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")})
check("plain file filed as it is", r.status_code == 200 and filed[-1][0] == "photo.jpg")

# --- duplicate
n1 = len(filed)
r = cap(kj, files={"file": ("photo.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")})
check("same file again -> 'Already saved', not filed twice", r.status_code == 200 and "Already saved" in r.json()["message"] and len(filed) == n1)

# --- magnet link (Windows/iPhone can share one)
r = cap(kj, data={"url": "magnet:?xt=urn:btih:" + "ab" * 20 + "&dn=debian.iso"})
check("magnet -> qBittorrent", r.status_code == 200 and any(p == "/api/v2/torrents/add" for p, _ in posted))

# --- CORS only for extensions
r = C.options("/capture", headers={"Origin": "https://evil.example.invalid", "Access-Control-Request-Method": "POST"})
check("web page preflight refused", r.status_code == 403)
r = C.options("/capture", headers={"Origin": EXT, "Access-Control-Request-Method": "POST"})
check("extension preflight allowed", r.status_code == 204 and r.headers.get("access-control-allow-origin") == EXT)
r = cap(kj, files={"file": ("b.txt", b"hello web", "text/plain")}, origin="https://evil.example.invalid")
check("a web page origin gets no CORS header (browser hides the answer)", "access-control-allow-origin" not in r.headers)

# --- revoke
kid = C.get("/capture/api/keys", headers=S()).json()["keys"][0]["id"]
check("revoke needs same-origin", C.post(f"/capture/api/keys/{kid}/revoke", headers=S(site="cross-site")).status_code == 403)
check("casey cannot revoke jason's key", C.post(f"/capture/api/keys/{kid}/revoke", headers=S("casey")).json().get("revoked") == 0)
C.post(f"/capture/api/keys/{kid}/revoke", headers=S())
check("revoked key -> 401", cap(kj, data={"text": "after revoke"}).status_code == 401)

# --- per-hour cap (8)
k2 = mint(label="Phone")
last = None
for i in range(12):
    last = cap(k2, files={"file": (f"n{i}.txt", f"note {i}".encode(), "text/plain")})
check("per-hour cap -> 429", last.status_code == 429)

# --- gatekeeper: no sign-in level needed, Caddy's service key still needed from other peers
r = OUT.post("/capture", headers={"Authorization": "Bearer " + k2})
check("other peer without the service key -> 403", r.status_code == 403)

# --- /share still goes through share.process()
n2 = len(filed)
r = C.post("/share", headers={**S(), "Accept": "application/json"}, files={"files": ("x.pdf", b"%PDF-1.4 x", "application/pdf")})
check("/share still files through process()", r.status_code == 200 and len(filed) == n2 + 1)

# --- page + script
check("setup page needs sign-in", C.get("/capture/", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 403)
pg = C.get("/capture/", headers=S())
check("setup page loads with its CSS/JS by SRI", pg.status_code == 200 and 'src="/assets/capture.js" integrity="sha384-' in pg.text)
check("GET /capture redirects to the page", C.get("/capture", headers=S(), follow_redirects=False).status_code == 308)
sc = C.get("/capture/sendto.ps1", headers=S())
check("sendto.ps1 served, no key in it, URL filled in", sc.status_code == 200 and "@@CAPTURE_URL@@" not in sc.text
      and "/capture" in sc.text and "ns_" not in sc.text)

# --- log hygiene
log = (T / "intake.log").read_text()
check("log has outcomes", "capture:" in log and "filed" in log)
check("log never holds a key or a link", kj not in log and k2 not in log and "bank.example" not in log and "btih" not in log)

print("ALL PASS" if not fails else "SOME FAILED")
sys.exit(1 if fails else 0)
