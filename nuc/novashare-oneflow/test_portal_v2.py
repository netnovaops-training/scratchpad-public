"""test_portal_v2.py - proof for T1075 step 3 (the /v2 one-flow page). Run INSIDE the intake image, in a folder
where app.py has both patch_app_jobs.py and patch_app_v2.py applied:

    docker run --rm --user 1000:1000 -e TMPDIR=/tmp -v <dir>:/t:ro -w /t --entrypoint python IMAGE test_portal_v2.py

Checks: /v2 needs a gate identity (401 without); 200 with one; strict CSP header; no inline script/style/handler;
every script/style same-origin with a matching SRI hash; the JS never uses innerHTML/outerHTML/insertAdjacentHTML/
document.write (Trusted Types are required on this origin); admin links for the admin only; the private-library
flag only for PRIVATE_OK; an unmapped sign-in sees the not-mapped note; the old page at / still renders.
Functions: check. Variables: fails, C, J, Z, U.
"""
import base64
import hashlib
import os
import pathlib
import re
import sys
import tempfile

T = pathlib.Path(tempfile.mkdtemp(prefix="v2test-"))
(T / "drop.toml").write_text("""[brand]
name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["j@example.invalid"]
private = true
[[person]]
id = "casey"
name = "Casey"
emails = ["z@example.invalid"]
""")
os.environ.update(DROP_CONFIG=str(T / "drop.toml"), INTAKE_KEY="k-test", INTAKE_TOKEN="t-test",
                  INTAKE_ALLOWED_PEERS="127.0.0.1", INTAKE_SERVICE_PEERS="192.168.1.100",
                  INTAKE_EDGE_PEERS="127.0.0.1", INTAKE_JOBS=str(T / "jobs"),
                  INTAKE_STAGE=str(T / "stage"), INTAKE_UNSORTED=str(T / "unsorted"), INTAKE_LOG=str(T / "intake.log"),
                  INTAKE_DEVICES_DB=str(T / "devices.db"), INTAKE_RELAY_DIR=str(T / "relay"),
                  INTAKE_ABYSS_ORIGIN="https://abyss.example.invalid")
for k in ("LLM_BASE", "AUTH_LEVELS_URL", "GOTENBERG_URL"):
    os.environ.setdefault(k, "http://10.255.255.1")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

fails = 0


def check(label, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + label, flush=True)
    fails += not ok


import app  # noqa: E402
import portal  # noqa: E402
import portal_v2  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

C = TestClient(app.app, client=("127.0.0.1", 50000), follow_redirects=False)
H = {"X-Auth-Level": "full", "Sec-Fetch-Site": "same-origin", "X-Novashare": "1"}
J = {**H, "X-Auth-Email": "j@example.invalid"}
Z = {**H, "X-Auth-Email": "z@example.invalid"}
U = {**H, "X-Auth-Email": "nobody@example.invalid"}

r0 = C.get("/v2", headers=H)
check("no gate identity: 401 (never a page that files as nobody)", r0.status_code == 401)

rj, rz, ru = C.get("/v2", headers=J), C.get("/v2", headers=Z), C.get("/v2", headers=U)
check("200 for a signed-in person", rj.status_code == 200 and rz.status_code == 200 and ru.status_code == 200)
csp = rj.headers.get("content-security-policy", "")
check("strict site CSP on /v2 (script-src 'self', Trusted Types, no unsafe-inline)",
      "script-src 'self'" in csp and "require-trusted-types-for 'script'" in csp and "unsafe-inline" not in csp)


def sri_of(b: bytes, alg: str) -> str:
    return alg + "-" + base64.b64encode(hashlib.new(alg, b).digest()).decode()


h = rj.text
probs = []
for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", h, flags=re.S | re.I):
    if "src=" not in m.group(1) or m.group(2).strip():
        probs.append("inline script")
if re.search(r"<style\b", h, re.I) or re.search(r"\sstyle\s*=", h, re.I):
    probs.append("inline style")
if re.search(r"<[a-z][^>]*\son[a-z]+\s*=", h, re.I) or "javascript:" in h.lower():
    probs.append("handler / javascript: URL")
tags = list(re.finditer(r'<(?:script|link)\b[^>]*?(?:src|href)="([^"]+)"[^>]*?integrity="([^"]+)"', h))
for m in tags:
    url, want = m.group(1), m.group(2)
    if url.startswith("http") or url.startswith("//"):
        probs.append("third-party " + url)
        continue
    if sri_of(C.get(url, headers=J).content, want.split("-")[0]) != want:
        probs.append("SRI mismatch " + url)
check(f"no inline code, {len(tags)} same-origin assets with matching SRI", not probs and len(tags) == 3)
for p in probs:
    print("    " + p)

js = C.get("/assets/portal_v2.js", headers=J).text
check("JS has no innerHTML / outerHTML / insertAdjacentHTML / document.write (Trusted Types)",
      not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", js))
check("JS polls status/<id> and sends via Atomic.send and share",
      "'status/' + encodeURIComponent" in js and "Atomic.send(" in js and "fetch('share'" in js)
check("open_url only used when it starts with https://", "/^https:\\/\\//.test(u)" in js)

check("admin links for the admin only", "Old drop page" in rj.text and "Old drop page" not in rz.text
      and "qBittorrent" not in rz.text)
priv_j = 'data-private="1"' in rj.text
check("private-library question flag only for PRIVATE_OK",
      priv_j == ("j@example.invalid" in portal.PRIVATE_OK) and 'data-private="0"' in rz.text)
check("unmapped sign-in sees the not-mapped note; mapped people do not",
      "not mapped to a person" in ru.text and "not mapped to a person" not in rj.text)
check("greets by name, escapes nothing raw", "Filing as Jason" in rj.text and "Filing as Casey" in rz.text)
check("old page at / still renders", C.get("/", headers=J).status_code == 200)
check("unknown asset 404", C.get("/assets/nope.js", headers=J).status_code == 404)

# T1075 step 4 (share step): hands the phone's copy to the existing picker, never a new send path.
import dropconfig  # noqa: E402
horizon = dropconfig.BRAND.get("theme") == "horizon"
check("share step flag follows the horizon theme (not INTAKE_SHARE_PICKER, off live since T1066)",
      ('data-picker="1"' if horizon else 'data-picker="0"') in rj.text)
check("share step writes the share-sheet record to novashare-pick and opens relay/share?k=",
      "indexedDB.open('novashare-pick', 1)" in js and "location.assign('relay/share?k=' + encodeURIComponent(key))" in js
      and "Share it with someone?" in js and "No thanks" in js)
check("share step hidden after 'Not saved' and without the picker", "if (!PICKER || allBad" in js)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
