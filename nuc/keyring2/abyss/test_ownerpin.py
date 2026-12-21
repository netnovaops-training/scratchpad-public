#!/usr/bin/env python3
"""test_ownerpin.py - Abyss OWNER PIN (ownerpin.py), plain script, 2026-11-24.

    docker build --target test -t abyss-test . && docker run --rm abyss-test python test_ownerpin.py

In-process (TestClient), scratch folders, talks to nothing live. A Python twin of ownerpin.js makes the PIN wraps.
Checks: admin only; set once (409 again); S only for the right v; 5 wrong -> 429 + an alert line (no PIN, no v in
it); a right PIN during the lockout still 429; 3 lockouts in 24 h -> 24 h; pwrap round trip on an album and a
managed item (any device: only PIN + server); new album with a pwrap; bad pwrap 400; change PIN re-wraps every PIN
record and refuses a partial list; replacing a wrap and forget need v (T1024); forget drops the PIN and every pwrap; the store holds no PIN; the link routes are
untouched (an album link still opens). Last line "ALL PASS" or "SOME FAILED".
"""
import base64
import hashlib
import json
import os
import tempfile
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
DATA = tempfile.mkdtemp(prefix="abyss-pin-test-")
ALERTS = tempfile.mkdtemp(prefix="abyss-pin-alerts-")
ALERT = os.path.join(ALERTS, "abyss.alert")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIN_IP_LIMIT": "1000",
                   "ABYSS_ALERT_FILE": ALERT, "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                       # noqa: E402
import ownerpin                                           # noqa: E402
from starlette.testclient import TestClient               # noqa: E402

fails = 0
H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": TEST_PROXY}


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra)[:160] + "]") if extra else ""), flush=True)


b64u = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()          # noqa: E731
unb64u = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))        # noqa: E731
stretch = lambda pin, salt: PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,  # noqa: E731
                                       iterations=600000).derive(pin.encode())


def seal(key, plain, aad):
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, plain, aad.encode())


def kek(pk, s, salt, rid):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt,
                info=("abyss-owner-pin/kek/v1|abyss-album/" + rid).encode()).derive(pk + s)


def pwrap(pk, s, rid, key):
    salt = os.urandom(16)
    return {"salt": b64u(salt), "box": b64u(seal(kek(pk, s, salt, rid), key, "abyss-owner-pin/wrap/v1|abyss-album/" + rid))}


def popen(pk, s, rid, w):
    box = unb64u(w["box"])
    return AESGCM(kek(pk, s, unb64u(w["salt"]), rid)).decrypt(box[:12], box[12:],
                                                               ("abyss-owner-pin/wrap/v1|abyss-album/" + rid).encode())


def salts(pin):
    sv, sk = os.urandom(16), os.urandom(16)
    return sv, sk, {"salt_v": b64u(sv), "salt_k": b64u(sk), "verifier": hashlib.sha256(stretch(pin, sv)).hexdigest()}


def new_album(c, extra=None):
    aid, k = b64u(os.urandom(16)), os.urandom(32)
    body = {"id": aid, "name_ct": b64u(seal(k, b"n", "abyss-album/name/v1|" + aid)), "wraps": [],
            "rwrap": b64u(seal(os.urandom(32), k, "abyss-album/recovery/v1|" + aid))}
    body.update(extra(aid, k) if extra else {})
    return c.post("/api/album/new", headers=H, json=body), aid, k


def alerts():
    try:
        return open(ALERT).read()
    except OSError:
        return ""


PIN, PIN2 = "48151623", "27182818"
with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:
    check("not admin -> 403", c.get("/api/owner-pin").status_code == 403
          and c.post("/api/owner-pin/unlock", json={"v": "0" * 64}).status_code == 403)
    check("no PIN yet: set false", c.get("/api/owner-pin", headers=H).json() == {"set": False, "iter": 600000})
    r, a1, k1 = new_album(c)
    check("album without a PIN (browser-key path) still made", r.status_code == 201)
    check("wrap before a PIN -> 409", c.post("/api/owner-pin/wrap/" + a1, headers=H,
                                            json={"pwrap": {"salt": b64u(b"x" * 16), "box": b64u(b"y" * 60)}}).status_code == 409)
    sv, sk, body = salts(PIN)
    check("set -> 201", c.post("/api/owner-pin/set", headers=H, json=body).status_code == 201)
    check("set again -> 409", c.post("/api/owner-pin/set", headers=H, json=salts(PIN2)[2]).status_code == 409)
    st = c.get("/api/owner-pin", headers=H).json()
    check("state: set, salts, no verifier or S shown", st["set"] and st["salt_v"] == b64u(sv) and "verifier" not in st and "s" not in st)
    v = stretch(PIN, sv).hex()
    r = c.post("/api/owner-pin/unlock", headers=H, json={"v": v})
    check("right v -> S (32 bytes)", r.status_code == 200 and len(unb64u(r.json()["s"])) == 32)
    S = unb64u(r.json()["s"])
    pk = stretch(PIN, sk)
    # migrate album 1 (the browser that made it), then a fresh "device" opens it with only the PIN + server
    check("migration: pwrap on album 1", c.post("/api/owner-pin/wrap/" + a1, headers=H,
                                                json={"pwrap": pwrap(pk, S, a1, k1)}).status_code == 200)
    g = c.get("/api/album/" + a1, headers=H).json()
    S2 = unb64u(c.post("/api/owner-pin/unlock", headers=H, json={"v": stretch(PIN, unb64u(st["salt_v"])).hex()}).json()["s"])
    check("fresh device: PIN alone (+ server) opens album 1", popen(stretch(PIN, unb64u(st["salt_k"])), S2, a1, g["pwrap"]) == k1)
    check("list shows the pwrap", any(x["id"] == a1 and x["pwrap"] for x in c.get("/api/album/list", headers=H).json()["albums"]))
    r, a2, k2 = new_album(c, lambda aid, k: {"pwrap": pwrap(pk, S, aid, k)})
    check("album 2 made with a pwrap", r.status_code == 201 and popen(pk, S, a2, c.get("/api/album/" + a2, headers=H).json()["pwrap"]) == k2)
    r, _, _ = new_album(c, lambda aid, k: {"pwrap": {"salt": "x", "box": "y"}})
    check("bad pwrap -> 400", r.status_code == 400)
    mid, km = b64u(os.urandom(16)), os.urandom(32)
    r = c.post("/api/managed/new", headers=H, json={"id": mid, "name": "pin-item", "wraps": [], "pwrap": pwrap(pk, S, mid, km),
                                                    "rwrap": b64u(seal(os.urandom(32), km, "abyss-album/recovery/v1|" + mid))})
    m = next(x for x in c.get("/api/managed/list", headers=H).json()["items"] if x["id"] == mid)
    check("managed item with a pwrap opens with the PIN", r.status_code == 201 and popen(pk, S, mid, m["pwrap"]) == km)

    # a link on album 1 still opens for a recipient (the link routes are untouched)
    k1l = os.urandom(32)
    gid = b64u(os.urandom(16))
    kekl = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"abyss-album/grant-kek/v1").derive(k1l)
    proof = hashlib.sha256(HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"abyss-open").derive(k1l)).hexdigest()
    r = c.post("/api/album/%s/grants" % a1, headers=H, json={"id": gid, "label": "Casey", "kind": "open", "proof": proof,
                                                           "gwrap": b64u(seal(kekl, k1, "abyss-album/grant/v1|%s|%s" % (a1, gid)))})
    check("link made on a PIN album", r.status_code in (200, 201), r.text)
    path = r.json().get("path", "")
    check("recipient page for the link opens (no PIN, no sign-in)", path and c.get(path).status_code == 200, path)

    # wrong tries: 4 wrong = 403 with tries left, 5th = 429 + alert; right PIN during the lockout = 429
    bad = stretch("00000000", sv).hex()
    codes = [c.post("/api/owner-pin/unlock", headers=H, json={"v": bad}).status_code for _ in range(4)]
    check("4 wrong -> 403 each", codes == [403] * 4, codes)
    r = c.post("/api/owner-pin/unlock", headers=H, json={"v": bad})
    check("5th wrong -> 429 locked 15 min", r.status_code == 429 and "15 minutes" in r.json()["error"], r.text)
    al = alerts()
    check("alert line written (no PIN, no v)", "owner PIN locked for 15 minutes" in al and PIN not in al and bad not in al, al)
    check("right PIN while locked -> 429", c.post("/api/owner-pin/unlock", headers=H, json={"v": v}).status_code == 429)
    check("state shows locked_until", c.get("/api/owner-pin", headers=H).json()["locked_until"] > time.time())
    # two more lockouts in 24 h -> 24 h
    me = ADMIN
    for _ in range(2):
        rec = ownerpin._read(me); rec["locked_until"] = 0; ownerpin._write(me, rec)
        for _ in range(5):
            r = c.post("/api/owner-pin/unlock", headers=H, json={"v": bad})
    check("3rd lockout in 24 h -> 24 hours", r.status_code == 429 and "24 hours" in r.json()["error"], r.text)
    check("alert says 24 hours", "locked for 24 hours" in alerts())
    rec = ownerpin._read(me); rec["locked_until"] = 0; rec["lockouts"] = []; ownerpin._write(me, rec)
    check("after the lockout: right PIN works, count cleared",
          c.post("/api/owner-pin/unlock", headers=H, json={"v": v}).status_code == 200 and ownerpin._read(me)["wrong"] == [])

    # change: all PIN records re-wrapped, partial list refused
    sv2, sk2, body2 = salts(PIN2)
    pk2 = stretch(PIN2, sk2)
    full = {a1: pwrap(pk2, S, a1, k1), a2: pwrap(pk2, S, a2, k2), mid: pwrap(pk2, S, mid, km)}
    r = c.post("/api/owner-pin/change", headers=H, json=dict(body2, v=v, pwraps={a1: full[a1]}))
    check("change with a partial list -> 409, nothing changed", r.status_code == 409
          and c.post("/api/owner-pin/unlock", headers=H, json={"v": v}).status_code == 200)
    r = c.post("/api/owner-pin/change", headers=H, json=dict(body2, v=v, pwraps=full))
    check("change -> 200", r.status_code == 200, r.text)
    v2 = stretch(PIN2, sv2).hex()
    check("old PIN refused, new PIN opens S", c.post("/api/owner-pin/unlock", headers=H, json={"v": v}).status_code == 403
          and c.post("/api/owner-pin/unlock", headers=H, json={"v": v2}).status_code == 200)
    check("album 2 opens with the new PIN", popen(pk2, S, a2, c.get("/api/album/" + a2, headers=H).json()["pwrap"]) == k2)

    # the store holds no PIN or stretched PIN
    blob = b""
    for root, _, files in os.walk(DATA):
        for f in files:
            blob += open(os.path.join(root, f), "rb").read()
    check("store: no PIN, no v, no stretched key", PIN.encode() not in blob and PIN2.encode() not in blob
          and v2.encode() not in blob and pk2.hex().encode() not in blob)

    # T1024: replacing a wrap needs the PIN (adding a first wrap does not, see "migration" above)
    junk = {"pwrap": pwrap(pk2, S, a2, os.urandom(32))}
    r = c.post("/api/owner-pin/wrap/" + a2, headers=H, json=junk)
    check("replace a wrap without v -> 403, wrap unchanged", r.status_code == 403
          and popen(pk2, S, a2, c.get("/api/album/" + a2, headers=H).json()["pwrap"]) == k2, r.text)
    good = pwrap(pk2, S, a2, k2)
    r = c.post("/api/owner-pin/wrap/" + a2, headers=H, json={"pwrap": good, "v": v2})
    check("replace a wrap with the right v -> 200", r.status_code == 200, r.text)
    # forget: needs v; wrong tries count
    r = c.post("/api/owner-pin/forget", headers=H, json={})
    check("forget without v -> 403, PIN kept", r.status_code == 403 and c.get("/api/owner-pin", headers=H).json()["set"], r.text)
    r = c.post("/api/owner-pin/forget", headers=H, json={"v": bad})
    check("forget with a wrong v -> 403 and counts", r.status_code == 403 and len(ownerpin._read(me)["wrong"]) == 2, r.text)
    check("forget -> 200", c.post("/api/owner-pin/forget", headers=H, json={"v": v2}).status_code == 200)
    check("no PIN, no pwrap left", not c.get("/api/owner-pin", headers=H).json()["set"]
          and not c.get("/api/album/" + a2, headers=H).json()["pwrap"])
print("ALL PASS" if not fails else "SOME FAILED", flush=True)
raise SystemExit(1 if fails else 0)
