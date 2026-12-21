#!/usr/bin/env python3
"""test_ownerpasskey.py - Abyss owner PASSKEY unlock (ownerpasskey.py), plain script, 2026-12-05 autopilot.

    docker build --target test -t abyss-test . && docker run --rm abyss-test python test_ownerpasskey.py

In-process (TestClient), scratch folders, talks to nothing live. A tiny software authenticator (P-256, "none"
attestation, UP+UV flags) makes real WebAuthn responses, so py_webauthn checks them exactly as it would a phone's.
PRF is a browser/authenticator feature the server never sees, so it is not modelled here (the browser test with
Chrome's virtual authenticator covers it, build step 4).
Checks: admin only; options need a PIN; register needs the right v (wrong v counts toward the lockout); a good
register stores the key and no PIN/v; GET lists it without keys or wraps; unlock -> s + pkwrap; replayed
assertion -> 403; expired challenge -> 403; wrong origin / rpId -> 403; UV flag missing -> 403; sign count going
back (clone) -> 403; unknown credential -> 403; register challenge cannot be used for unlock; 5 bad assertions ->
429 and a right one is still 429 while locked; PIN change drops passkeys; remove needs v; forget drops all; no
log line holds s or the wrap. Last line "ALL PASS" or "SOME FAILED".
"""
import base64
import contextlib
import hashlib
import io
import json
import os
import struct
import tempfile
import time

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
ORIGIN = "https://abyss.example.test"
RP_ID = "abyss.example.test"
DATA = tempfile.mkdtemp(prefix="abyss-pk-test-")
ALERT = os.path.join(tempfile.mkdtemp(prefix="abyss-pk-alerts-"), "abyss.alert")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": ORIGIN, "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIN_IP_LIMIT": "1000",
                   "ABYSS_ALERT_FILE": ALERT, "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                       # noqa: E402
import ownerpasskey                                       # noqa: E402
import ownerpin                                           # noqa: E402
from starlette.testclient import TestClient               # noqa: E402

fails = 0
H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": TEST_PROXY, "Origin": ORIGIN}
b64u = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()          # noqa: E731
unb64u = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))        # noqa: E731


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:160] + "]") if extra else ""), flush=True)


class Authenticator:
    """Software passkey: one P-256 credential, sign count kept like a real one (or forced for the clone test)."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.cid = os.urandom(32)
        self.count = 0

    def _cose(self):
        n = self.key.public_key().public_numbers()
        return cbor2.dumps({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})

    def _cdj(self, typ, challenge, origin):
        return json.dumps({"type": typ, "challenge": challenge, "origin": origin, "crossOrigin": False}).encode()

    def create(self, opts, origin=ORIGIN, rp_id=RP_ID):
        pk = opts["publicKey"]
        cdj = self._cdj("webauthn.create", pk["challenge"], origin)
        ad = (hashlib.sha256(rp_id.encode()).digest() + bytes([0x45]) + struct.pack(">I", 0)
              + b"\0" * 16 + struct.pack(">H", len(self.cid)) + self.cid + self._cose())
        att = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": ad})
        return {"id": b64u(self.cid), "rawId": b64u(self.cid), "type": "public-key",
                "response": {"clientDataJSON": b64u(cdj), "attestationObject": b64u(att)}}

    def get(self, opts, origin=ORIGIN, rp_id=RP_ID, flags=0x05, count=None):
        self.count = self.count + 1 if count is None else count
        cdj = self._cdj("webauthn.get", opts["publicKey"]["challenge"], origin)
        ad = hashlib.sha256(rp_id.encode()).digest() + bytes([flags]) + struct.pack(">I", self.count)
        sig = self.key.sign(ad + hashlib.sha256(cdj).digest(), ec.ECDSA(hashes.SHA256()))
        return {"id": b64u(self.cid), "rawId": b64u(self.cid), "type": "public-key",
                "response": {"clientDataJSON": b64u(cdj), "authenticatorData": b64u(ad), "signature": b64u(sig)}}


def pin_set(c, v):
    return c.post("/api/owner-pin/set", headers=H, json={
        "salt_v": b64u(os.urandom(16)), "salt_k": b64u(os.urandom(16)), "verifier": hashlib.sha256(v).hexdigest()})


def opts(c, purpose):
    return c.post("/api/owner-pin/passkey/options", headers=H, json={"purpose": purpose})


def pkwrap():
    return {"salt": b64u(os.urandom(16)), "box": b64u(os.urandom(60))}


def reset_lock():
    rec = ownerpin._read(ADMIN)
    rec.update(wrong=[], lockouts=[], locked_until=0)
    ownerpin._write(ADMIN, rec)


def main():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        c = TestClient(abyss.app)
    print(out.getvalue(), end="")
    v = os.urandom(32)
    vh = v.hex()
    log = io.StringIO()

    r = c.post("/api/owner-pin/passkey/options", headers={**H, "X-Auth-Email": "eve@example.test"},
               json={"purpose": "register"})
    check("not admin -> 403", r.status_code == 403, r.status_code)
    check("options before a PIN -> 409", opts(c, "register").status_code == 409)
    check("set PIN", pin_set(c, v).status_code == 201)
    check("unlock options with no passkey -> 404", opts(c, "unlock").status_code == 404)
    check("bad purpose -> 400", opts(c, "x").status_code == 400)

    a = Authenticator()
    o = opts(c, "register").json()
    check("register options carry prf_salt + UV required",
          o.get("prf_salt") == ownerpasskey.PRF_SALT
          and o["publicKey"]["authenticatorSelection"]["userVerification"] == "required", o)
    w = pkwrap()
    r = c.post("/api/owner-pin/passkey/register", headers=H,
               json={"v": "00" * 32, "credential": a.create(o), "pkwrap": w, "label": "Brave"})
    check("register with wrong v -> 403", r.status_code == 403, r.text)
    check("wrong v counted", len(ownerpin._read(ADMIN).get("wrong", [])) == 1)
    o = opts(c, "register").json()
    with contextlib.redirect_stdout(log):
        r = c.post("/api/owner-pin/passkey/register", headers=H,
                   json={"v": vh, "credential": a.create(o), "pkwrap": w, "label": "Brave"})
    check("register with right v -> 201", r.status_code == 201, r.text)
    o2 = opts(c, "register").json()
    r = c.post("/api/owner-pin/passkey/register", headers=H,
               json={"v": vh, "credential": a.create(o2), "pkwrap": w, "label": "again"})
    check("same passkey twice -> 409", r.status_code == 409, r.text)
    o3 = opts(c, "register").json()
    r = c.post("/api/owner-pin/passkey/register", headers=H,
               json={"v": vh, "credential": Authenticator().create(o3, origin="https://evil.example"), "pkwrap": w})
    check("register from another origin -> 403", r.status_code == 403, r.text)
    raw = open(ownerpin._path(ADMIN)).read()
    check("store holds no v", vh not in raw)
    g = c.get("/api/owner-pin", headers=H).json()
    check("GET lists the passkey without key or wrap",
          len(g.get("passkeys", [])) == 1 and set(g["passkeys"][0]) == {"id", "label", "added", "last_used"}, g)

    S = ownerpin._read(ADMIN)["s"]
    o = opts(c, "unlock").json()
    cred = a.get(o)
    with contextlib.redirect_stdout(log):
        r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": cred})
    check("unlock -> s + pkwrap", r.status_code == 200 and r.json().get("s") == S and r.json().get("pkwrap") == w, r.text)
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": cred})
    check("replayed assertion -> 403", r.status_code == 403, r.text)
    reset_lock()

    o = opts(c, "unlock").json()
    ownerpasskey._chal[(ADMIN, "unlock")] = (ownerpasskey._chal[(ADMIN, "unlock")][0], time.time() - 1)
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o)})
    check("expired challenge -> 403", r.status_code == 403, r.text)
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o, origin="https://evil.example")})
    check("wrong origin -> 403", r.status_code == 403, r.text)
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o, rp_id="evil.example")})
    check("wrong rpId -> 403", r.status_code == 403, r.text)
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o, flags=0x01)})
    check("no user verification -> 403", r.status_code == 403, r.text)
    reset_lock()
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o, count=1)})
    check("sign count went back (clone) -> 403", r.status_code == 403, r.text)
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": Authenticator().get(o)})
    check("unknown passkey -> 403", r.status_code == 403, r.text)
    o = opts(c, "register").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o)})
    check("register challenge refused for unlock -> 403", r.status_code == 403, r.text)
    reset_lock()

    codes = []
    for _ in range(5):
        o = opts(c, "unlock").json()
        codes.append(c.post("/api/owner-pin/passkey/unlock", headers=H,
                            json={"credential": a.get(o, origin="https://evil.example")}).status_code)
    check("5 bad assertions -> 403 x4 then 429", codes == [403] * 4 + [429], codes)
    o = opts(c, "unlock").json()
    r = c.post("/api/owner-pin/passkey/unlock", headers=H, json={"credential": a.get(o)})
    check("good assertion while locked -> 429", r.status_code == 429, r.text)
    check("lockout alert written", os.path.exists(ALERT) and "locked" in open(ALERT).read())
    reset_lock()

    r = c.post("/api/owner-pin/passkey/remove", headers=H, json={"v": "00" * 32, "id": b64u(a.cid)})
    check("remove with wrong v -> 403", r.status_code == 403, r.text)
    r = c.post("/api/owner-pin/passkey/remove", headers=H, json={"v": vh, "id": b64u(a.cid)})
    check("remove with right v -> ok", r.status_code == 200 and not ownerpin._read(ADMIN).get("passkeys"), r.text)

    o = opts(c, "register").json()
    c.post("/api/owner-pin/passkey/register", headers=H,
           json={"v": vh, "credential": a.create(o), "pkwrap": w})
    v2 = os.urandom(32)
    r = c.post("/api/owner-pin/change", headers=H, json={
        "v": vh, "salt_v": b64u(os.urandom(16)), "salt_k": b64u(os.urandom(16)),
        "verifier": hashlib.sha256(v2).hexdigest(), "s": b64u(os.urandom(32)), "pwraps": {}})
    check("PIN change ok", r.status_code == 200, r.text)
    check("PIN change dropped passkeys", not ownerpin._read(ADMIN).get("passkeys"))

    o = opts(c, "register").json()
    c.post("/api/owner-pin/passkey/register", headers=H,
           json={"v": v2.hex(), "credential": a.create(o), "pkwrap": w})
    check("re-added after change", len(ownerpin._read(ADMIN).get("passkeys", [])) == 1)
    r = c.post("/api/owner-pin/forget", headers=H, json={"v": v2.hex()})
    check("forget drops the record and every passkey", r.status_code == 200 and not ownerpin._read(ADMIN))

    logs = log.getvalue()
    check("logs hold no s, v or wrap", S not in logs and vh not in logs and w["box"] not in logs, logs[-200:])
    print("ALL PASS" if not fails else "SOME FAILED")
    return fails


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
