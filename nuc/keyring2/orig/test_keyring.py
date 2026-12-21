"""test_keyring.py - abyss_keyring.py (the Novashare keyring for Abyss albums, 2026-11-24). Run INSIDE the patched
intake image (SWAP-PATCH.sh does exactly this):

    docker run --rm --entrypoint python IMAGE test_keyring.py

Own drop.toml (fake people), temp folders, no mount. Checks: the page needs a signed-in, full-level household person
(as /devices), it names only the configured Abyss origin, its COOP lets Abyss keep the popup handle, the CSP is the
Devices page's strict one, the script's SRI matches the served bytes, the script only takes messages from that
origin and from window.opener, and only abyss-album ids. Last line: "ALL PASS" or "SOME FAILED".
"""
import base64
import hashlib
import os
import pathlib
import sys
import tempfile

T = pathlib.Path(tempfile.mkdtemp(prefix="kringtest-"))
(T / "drop.toml").write_text("""[brand]
name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["j@example.invalid"]
""")
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "unsorted"),
                  INTAKE_LOG=str(T / "intake.log"), INTAKE_DEVICES_DB=str(T / "devices.db"),
                  INTAKE_ABYSS_ORIGIN="https://abyss.example.test")
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import app  # noqa: E402
import abyss_keyring  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


C = TestClient(app.app, client=("127.0.0.1", 50000))
FULL = {"X-Drop-Key": "k-test", "X-Auth-Email": "j@example.invalid", "X-Auth-Level": "full"}
check("no sign-in -> 403", C.get("/keyring", headers={"X-Drop-Key": "k-test"}).status_code == 403)
check("view-only level -> 403", C.get("/keyring", headers=dict(FULL, **{"X-Auth-Level": "view"})).status_code == 403)
check("someone outside the household -> 403",
      C.get("/keyring", headers=dict(FULL, **{"X-Auth-Email": "x@example.invalid"})).status_code == 403)
r = C.get("/keyring", headers=FULL)
check("signed-in household person -> 200", r.status_code == 200)
check("COOP unsafe-none (Abyss keeps the popup handle)", r.headers.get("cross-origin-opener-policy") == "unsafe-none")
check("strict CSP with Trusted Types, no frames", "require-trusted-types-for 'script'" in r.headers.get("content-security-policy", "")
      and "frame-ancestors 'none'" in r.headers["content-security-policy"])
check("the page names only the configured Abyss origin", 'content="https://abyss.example.test"' in r.text)
js = C.get("/keyring/static/keyring.js", headers=FULL)
sri = "sha384-" + base64.b64encode(hashlib.sha384(js.content).digest()).decode()
check("keyring.js served, its SRI matches the page", js.status_code == 200 and sri in r.text)
check("keyring.js needs sign-in", C.get("/keyring/static/keyring.js", headers={"X-Drop-Key": "k-test"}).status_code == 403)
check("other static names -> 404", C.get("/keyring/static/x.js", headers=FULL).status_code == 404)
src = js.text
check("messages only from the Abyss origin AND window.opener",
      "e.origin !== ABYSS || e.source !== window.opener" in src)
check("answers only to the Abyss origin", "window.opener.postMessage(msg, ABYSS)" in src)
check("only abyss-album/<22> ids (relay transfer keys can't be asked for)",
      r"/^abyss-album\/[A-Za-z0-9_-]{22}$/" in src and src.count("ID_RE.test") >= 2)
check("every request waits for the Allow click", "$('allow').onclick" in src)
check("unpinned devices are skipped", "pins.devices[d.id] === fp" in src)
abyss_keyring.ABYSS_ORIGIN = ""
check("no Abyss origin configured -> 503", C.get("/keyring", headers=FULL).status_code == 503)
print("ALL PASS" if not fails else "SOME FAILED", flush=True)
sys.exit(1 if fails else 0)
