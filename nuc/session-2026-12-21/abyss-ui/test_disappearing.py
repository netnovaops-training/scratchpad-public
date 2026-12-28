#!/usr/bin/env python3
"""test_disappearing.py - "Disappearing view" on /new (2026-12-21, P1-UI-abyss-novashare-simplify-memory-send).

    docker build --target test -t abyss-test . && docker run --rm abyss-test python test_disappearing.py

A shareable link made with download:false (share.py) and max_views N (album.make_grant): the viewer is told there is
no Download, it opens N times, then 410; max_views outside 1..100 or not an int is refused; an ordinary share still
gets Download. In-process app with scratch folders (same setup as test_share.py); talks to nothing live.
"""
import base64
import hashlib
import json
import os
import sys
import tempfile
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ADMIN, PROXY = "jason@example.test", "proxy-test-" + "p" * 24
os.environ.update({"ABYSS_DATA": tempfile.mkdtemp(prefix="abyss-dv-"), "ABYSS_ADMIN_EMAILS": ADMIN,
                   "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SWEEP_SECONDS": "3600", "ABYSS_PROXY_SECRET": PROXY, "ABYSS_IP_LIMIT": "100000",
                   "ABYSS_PIN_IP_LIMIT": "1000", "ABYSS_FIND_AUTO": "0",
                   "ABYSS_ALERT_FILE": os.path.join(tempfile.mkdtemp(prefix="abyss-dv-al-"), "abyss.alert")})
os.environ.pop("ABYSS_FIND", None)
import app as abyss                                       # noqa: E402,F401  (env first)
from starlette.testclient import TestClient               # noqa: E402

ok_all = True
H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": PROXY}
OWNER = os.urandom(32)


def check(name, cond):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name, flush=True)


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def hkdf(ikm, info):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info.encode()).derive(ikm)


def seal(key, plain, aad):
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, plain, aad.encode())


def nid():
    return b64u(os.urandom(16))


def share(c, **extra):
    sid, ks = nid(), os.urandom(32)
    body = {"id": sid, "name_ct": b64u(seal(ks, b"date.jpg", "abyss-album/name/v1|" + sid)),
            "owrap": b64u(seal(OWNER, ks, "abyss-share/owner/v1|" + sid)), "okid": nid(), "stream": False, **extra}
    r = c.post("/api/share/new", json=body, headers=H)
    if r.status_code == 201:
        iid, ik, mime = nid(), os.urandom(32), b"image/jpeg"
        blob = seal(ik, len(mime).to_bytes(2, "big") + mime + b"PHOTO" * 100, "abyss-album/item/v1|%s|%s" % (sid, iid))
        meta = {"id": iid, "type": "image", "size": len(blob), "wrap": b64u(seal(ks, ik, "abyss-album/item-key/v1|%s|%s" % (sid, iid)))}
        c.post("/api/share/%s/item" % sid, content=blob, headers=dict(H, **{"X-Abyss-Meta": json.dumps(meta)}))
    return r, sid, ks


def link(c, sid, ks, **extra):
    gid, k1 = nid(), os.urandom(32)
    body = {"id": gid, "label": "Date", "kind": "until", "until": int(time.time()) + 86400,
            "proof": hashlib.sha256(hkdf(k1, "abyss-open")).hexdigest(), **extra}
    body["gwrap"] = b64u(seal(hkdf(k1, "abyss-album/grant-kek/v1"), ks, "abyss-album/grant/v1|%s|%s" % (sid, gid)))
    r = c.post("/api/share/%s/grants" % sid, json=body, headers=H)
    return r, k1, (r.json().get("token") if r.status_code == 201 else None)


def opens(c, tok, k1):
    """One full view like sview.js: open, then report the view done (ends the session)."""
    r = c.post("/api/a/%s/open" % tok, headers={"X-Abyss-Proof": hkdf(k1, "abyss-open").hex()})
    if r.status_code == 200:
        c.post("/api/a/%s/passed?done=1" % tok, headers={"X-Abyss-Proof": hkdf(k1, "abyss-open").hex(), "X-Abyss-Session": r.json()["sid"]})
    return r.status_code


with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:   # browsers send Origin
    check("download must be true/false", share(c, download="no")[0].status_code == 400)
    r, sid, ks = share(c, download=False)
    check("share with download:false -> 201", r.status_code == 201)
    for bad in (0, 101, "3", True):
        check("max_views %r -> 400" % (bad,), link(c, sid, ks, max_views=bad)[0].status_code == 400)
    rl, k1, tok = link(c, sid, ks, max_views=2)
    check("link with max_views 2 -> 201", rl.status_code == 201 and tok)
    info = c.get("/api/a/" + tok).json()
    check("viewer is told: no Download", info.get("download") is False)
    check("viewer is told: 2 views left", info.get("views_left") == 2)
    check("view 1 -> 200", opens(c, tok, k1) == 200)
    check("view 2 -> 200", opens(c, tok, k1) == 200)
    check("after 2 views: 0 left or gone", c.get("/api/a/" + tok).status_code == 410 or c.get("/api/a/" + tok).json().get("views_left") == 0)
    third = opens(c, tok, k1)
    check("view 3 -> refused (used up), got %s" % third, third in (403, 410))
    r2, sid2, ks2 = share(c)
    _, k2, tok2 = link(c, sid2, ks2)
    check("an ordinary share still has Download and no view limit",
          c.get("/api/a/" + tok2).json().get("download") is True and all(opens(c, tok2, k2) == 200 for _ in range(3)))

print("ALL PASS" if ok_all else "SOME FAILED")
sys.exit(0 if ok_all else 1)
