"""test_magnet_handler.py - proof for magnet_handler.py (T1063, 2026-11-28) against a FAKE qBittorrent. Run INSIDE the
patched image:

    docker run --rm --entrypoint python IMAGE test_magnet_handler.py

Checks: key minting is same-origin + full-access only and stores only a hash; a click with the right key + right
person sends the magnet to qBittorrent (category, save path) with no other step; no key / a wrong key / someone
else's key / a cross-site forged link send NOTHING; the same torrent twice within 10 minutes is added once; a
non-admin's magnet is held for Jason, not sent; qBittorrent down -> error row + the magnet kept in .failed; the key
limit revokes the oldest; the per-hour cap; non-magnet input refused; the page carries the strict headers and
no-referrer; the Drop page loads /assets/magnet.js with SRI; the log never holds the key or the full link.
Last line: "ALL PASS" or "SOME FAILED".
"""
import http.server
import os
import pathlib
import sqlite3
import sys
import tempfile
import threading
import urllib.parse

seen = []
state = {"up": True}


class Fake(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n)
        if not state["up"]:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"down")
            return
        seen.append((self.path, body))
        if self.path == "/api/v2/auth/login":
            self.send_response(200)
            self.send_header("Set-Cookie", "SID=abc; HttpOnly; path=/")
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
                  INTAKE_LOG=str(T / "intake.log"), INTAKE_MAGNET_DB=str(T / "magnet.db"),
                  INTAKE_MAGNET_KEYS_MAX="3", INTAKE_MAGNET_PER_HOUR="6", INTAKE_ADMIN="jason",
                  QBIT_URL=f"http://127.0.0.1:{srv.server_port}", QBIT_USER="jason", QBIT_PASS="right",
                  PENDING_ROOT=str(T / "pending"))
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import magnet_handler  # noqa: E402
import resumable  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

C = TestClient(app.app, client=("127.0.0.1", 50000))
EMAIL = {"jason": "j@example.invalid", "casey": "z@example.invalid"}
fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


def H(who="jason", site="same-origin", level="full"):
    h = {"X-Auth-Email": EMAIL.get(who, who), "X-Auth-Level": level, "Sec-Fetch-Site": site, "X-Novashare": "1"}
    return {k: v for k, v in h.items() if v is not None}


def mint(who="jason"):
    r = C.post("/magnet/api/key", headers=H(who))
    return r.json().get("key") if r.status_code == 200 else None


def mag(n):
    return f"magnet:?xt=urn:btih:{n:040x}&dn=ubuntu-{n}.iso&tr=udp%3A%2F%2Ftracker.example.invalid%3A1337"


def click(key, magnet, who="jason", site="cross-site"):
    q = urllib.parse.urlencode({"k": key or "", "u": magnet})
    return C.get(f"/magnet?{q}", headers=H(who, site=site))


def adds():
    return [b for p, b in seen if p == "/api/v2/torrents/add"]


# --- key minting
check("mint refused cross-site", C.post("/magnet/api/key", headers=H(site="cross-site")).status_code == 403)
check("mint refused without full access", C.post("/magnet/api/key", headers=H(level="view")).status_code == 403)
check("mint refused for an unknown sign-in", C.post("/magnet/api/key", headers=H("x@example.invalid")).status_code == 403)
kj = mint()
check("mint works same-origin + full", bool(kj) and magnet_handler.KEY_RE.fullmatch(kj) is not None)
db = sqlite3.connect(T / "magnet.db")
check("only the hash is stored", db.execute("SELECT COUNT(*) FROM handler_keys WHERE key_hash=?",
                                             (magnet_handler._hash(kj),)).fetchone()[0] == 1
      and db.execute("SELECT COUNT(*) FROM handler_keys WHERE key_hash=?", (kj,)).fetchone()[0] == 0)

# --- the happy path: a click sends it, no other step
r = click(kj, mag(1))
check("click with key -> 200 queued", r.status_code == 200 and "qBittorrent" in r.text and len(adds()) == 1)
check("sent with category + save path", b"category=novashare" in adds()[0] and b"savepath=" in adds()[0]
      and b"urn%3Abtih%3A" in adds()[0])
check("result page: strict CSP + no-referrer", "require-trusted-types-for" in r.headers.get("content-security-policy", "")
      and r.headers.get("referrer-policy") == "no-referrer")

# --- forged / wrong keys send nothing
n0 = len(adds())
check("no key -> refused", click("", mag(2)).status_code == 403)
check("made-up key -> refused", click("A" * 43, mag(2)).status_code == 403)
kz = mint("casey")
check("someone else's key -> refused", click(kz, mag(2), who="jason").status_code == 403)
check("not signed in -> refused", C.get("/magnet", params={"k": kj, "u": mag(2)},
                                        headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403)
check("nothing was sent by any of those", len(adds()) == n0)

# --- dedupe (refresh / back button)
r = click(kj, mag(1))
check("same torrent again -> 'already sent', not added twice", r.status_code == 200 and "Already sent" in r.text
      and len(adds()) == n0)

# --- non-admin: held for Jason
r = click(kz, mag(3), who="casey")
check("casey's magnet is held, not sent", r.status_code == 200 and "Kept for Jason" in r.text and len(adds()) == n0
      and any((T / "pending" / "casey" / "torrent").glob("*link.magnet")))

# --- qBittorrent down: error + kept in .failed
state["up"] = False
r = click(kj, mag(4))
state["up"] = True
kept = list(resumable.FAILED.rglob("link.magnet")) if resumable.FAILED.exists() else []
check("qBittorrent down -> error row + magnet kept in .failed", r.status_code == 200 and "kept safe" in r.text
      and len(kept) == 1 and "btih" in kept[0].read_text())

# --- not a magnet
check("not a magnet -> 400", click(kj, "https://example.invalid/file.iso").status_code == 400)

# --- key limit (MAX 3): the oldest is revoked
k2, k3, k4 = mint(), mint(), mint()
check("4th key revokes the oldest", click(kj, mag(5)).status_code == 403 and click(k4, mag(5)).status_code == 200)

# --- per-hour cap (6)
for i in range(10, 20):
    last = click(k4, mag(i))
check("per-hour cap answers 429", last.status_code == 429)

# --- Drop page loads magnet.js with SRI
page = C.get("/", headers=H()).text
check("Drop page loads /assets/magnet.js with integrity", 'src="/assets/magnet.js" integrity="sha384-' in page)
js = C.get("/assets/magnet.js", headers=H())
check("magnet.js served", js.status_code == 200 and "registerProtocolHandler" in js.text)

# --- log hygiene
log = (T / "intake.log").read_text() if (T / "intake.log").exists() else ""
check("log has outcomes", "magnet:" in log and "queued" in log)
check("log never holds a key or a full link", all(k not in log for k in (kj, kz, k2, k3, k4)) and "ubuntu-" not in log
      and "tracker.example" not in log)

print("ALL PASS" if not fails else "SOME FAILED")
sys.exit(1 if fails else 0)
