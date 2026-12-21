#!/usr/bin/env python3
"""test_album.py - Abyss albums (album.py) test, plain script like test_abyss.py, 2026-11-24.

    docker build --target test -t abyssalbum-sb-test . && docker run --rm abyssalbum-sb-test python test_album.py

Runs the app in-process (Starlette TestClient) with scratch folders. Python twins of album.js / aview.js crypto
(AES-GCM, HKDF, PBKDF2) make the album, its items and its links exactly like the browser does, then open them like
the viewer does and compare the decrypted bytes. A fake abyss-rb member answers the Stream checks. Talks to nothing
live. Prints PASS/FAIL per check; exit code 1 if any fail.
"""
import base64
import contextlib
import hashlib
import io
import json
import os
import secrets
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
TEST_RB = "rb-test-" + "r" * 32
DATA = tempfile.mkdtemp(prefix="abyss-album-test-")
ALERTS = tempfile.mkdtemp(prefix="abyss-album-alerts-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_RB_SECRET": TEST_RB,
                   "ABYSS_RB_NET": "10.251.31.0/24", "ABYSS_ALERT_FILE": os.path.join(ALERTS, "abyss.alert"),
                   "ABYSS_HANDOFF_ORIGIN": "https://drop.example.test", "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                       # noqa: E402  (env first)
import album                                              # noqa: E402
from starlette.testclient import TestClient               # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra else ""), flush=True)


# ---------------------------------------------------------------- Python twins of the browser crypto
def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hkdf(ikm, info):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info.encode()).derive(ikm)


def seal(key, plain, aad):
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, plain, aad.encode())


def unseal(key, blob, aad):
    return AESGCM(key).decrypt(blob[:12], blob[12:], aad.encode())


def new_id():
    return b64u(os.urandom(16))


def proof_header(k1):
    return {"X-Abyss-Proof": hkdf(k1, "abyss-open").hex()}


ADMIN_H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": TEST_PROXY}
PNG = b"\x89PNG\r\n\x1a\n" + b"ALBUM-PHOTO-PLAINTEXT" * 300
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"ALBUM-VIDEO-PLAINTEXT" * 400
PDF = b"%PDF-1.7\n" + b"ALBUM-PDF-PLAINTEXT" * 200 + b"\n%%EOF"
LATER = b"\x89PNG\r\n\x1a\n" + b"ALBUM-ADDED-LATER-PLAINTEXT" * 100
MARKERS = [b"ALBUM-PHOTO-PLAINTEXT", b"ALBUM-VIDEO-PLAINTEXT", b"ALBUM-PDF-PLAINTEXT", b"ALBUM-ADDED-LATER",
           b"Holiday album name", b"ftypmp42", b"%PDF"]


def new_album(c, name="Holiday album name", stream=False, wraps=None):
    aid, key, code = new_id(), os.urandom(32), os.urandom(20)
    body = {"id": aid, "name_ct": b64u(seal(key, name.encode(), "abyss-album/name/v1|" + aid)),
            "wraps": wraps or [], "rwrap": b64u(seal(hkdf(code, "abyss-album/recovery/v1"), key,
                                                     "abyss-album/recovery/v1|" + aid)), "stream": stream}
    r = c.post("/api/album/new", json=body, headers=ADMIN_H)
    return r, aid, key, code


def add_item(c, aid, key, data, mime, typ, iid=None):
    iid = iid or new_id()
    ik = os.urandom(32)
    plain = len(mime).to_bytes(2, "big") + mime + data
    blob = seal(ik, plain, "abyss-album/item/v1|%s|%s" % (aid, iid))
    meta = {"id": iid, "type": typ, "size": len(blob), "wrap": b64u(seal(key, ik, "abyss-album/item-key/v1|%s|%s" % (aid, iid)))}
    r = c.post("/api/album/%s/items" % aid, content=blob, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(meta)}))
    return r, iid


def new_grant(c, aid, key, label, kind, pin=None, until=None):
    gid, k1 = new_id(), os.urandom(32)
    body = {"id": gid, "label": label, "kind": kind, "proof": hashlib.sha256(hkdf(k1, "abyss-open")).hexdigest()}
    ikm = k1
    if until:
        body["until"] = until
    if pin:
        k2, salt = os.urandom(32), os.urandom(16)
        ver = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(pin.encode())
        body["pin"] = {"salt": salt.hex(), "iter": 600000, "k2": b64u(k2), "verifier": ver.hex()}
        ikm = k1 + k2
    body["gwrap"] = b64u(seal(hkdf(ikm, "abyss-album/grant-kek/v1"), key, "abyss-album/grant/v1|%s|%s" % (aid, gid)))
    r = c.post("/api/album/%s/grants" % aid, json=body, headers=ADMIN_H)
    return r, gid, k1, (body["pin"] if pin else None)


def view(c, token, k1, pin_ver=None, client=None):
    """Open like aview.js: proof, PIN, then K_album from gwrap and every item decrypted. (status, json, [plain])"""
    c = client or c
    kw = {"headers": proof_header(k1)}
    if pin_ver:
        kw["json"] = {"pin": pin_ver}
    r = c.post("/api/a/%s/open" % token, **kw)
    if r.status_code != 200:
        return r.status_code, r.json(), []
    j = r.json()
    ikm = k1 + (unb64u(j["k2"]) if j["k2"] else b"")
    kalb = unseal(hkdf(ikm, "abyss-album/grant-kek/v1"), unb64u(j["gwrap"]), "abyss-album/grant/v1|%s|%s" % (j["aid"], j["gid"]))
    out = []
    for it in j["items"]:
        b = c.get("/api/a/%s/item/%s" % (token, it["id"]), headers=dict(proof_header(k1), **{"X-Abyss-Session": j["sid"]}))
        if b.status_code != 200:
            out.append(None)
            continue
        ik = unseal(kalb, unb64u(it["wrap"]), "abyss-album/item-key/v1|%s|%s" % (j["aid"], it["id"]))
        p = unseal(ik, b.content, "abyss-album/item/v1|%s|%s" % (j["aid"], it["id"]))
        n = int.from_bytes(p[:2], "big")
        out.append(p[2 + n:])
    return 200, j, out


def sess_h(k1, j):
    return dict(proof_header(k1), **{"X-Abyss-Session": j["sid"]})


def alerts():
    try:
        return open(os.environ["ABYSS_ALERT_FILE"]).read()
    except OSError:
        return ""


with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:   # browsers send Origin (#8c)
    # ------------------------------------------------ who may reach the album API
    stranger = {"X-Auth-Email": "someone@example.test", "X-Abyss-Proxy": TEST_PROXY}
    no_secret = {"X-Auth-Email": ADMIN}
    for path in ("/album/", "/api/album/list", "/album/sw.js"):
        check("GET %s as a non-admin -> 403" % path, c.get(path, headers=stranger).status_code == 403)
        check("GET %s without the proxy secret -> 403" % path, c.get(path, headers=no_secret).status_code == 403)
        check("GET %s with nothing -> 403" % path, c.get(path).status_code == 403)
    r0, aid0, _, _ = new_album(c)
    for m, p in (("post", "/api/album/new"), ("post", "/api/album/%s/items" % aid0), ("post", "/api/album/%s/grants" % aid0),
                 ("post", "/api/album/%s/rename" % aid0), ("delete", "/api/album/%s" % aid0),
                 ("post", "/api/album/%s/grants/%s/revoke" % (aid0, new_id())), ("get", "/api/album/%s" % aid0),
                 ("post", "/album/share")):
        rr = getattr(c, m)(p, headers=stranger)
        check("%s %s as a non-admin -> 403" % (m.upper(), p.replace(aid0, "<aid>")), rr.status_code == 403)
    check("the manifest is public (Chrome fetches it without the cookie) and has the share target",
          c.get("/album/manifest.webmanifest").status_code == 200
          and c.get("/album/manifest.webmanifest").json()["share_target"]["action"] == "/album/share")
    check("the app icon is public PNG", c.get("/album/icon-192.png").content[:4] == b"\x89PNG")
    check("/album/ as admin -> 200, strict CSP, COOP same-origin (owner PIN: no popup)",
          (lambda r: r.status_code == 200 and "script-src 'self';" in r.headers["content-security-policy"]
           and r.headers["cross-origin-opener-policy"] == "same-origin"
           and b"https://drop.example.test" in r.content)(c.get("/album/", headers=ADMIN_H)))
    check("the share-target fallback never reads the body: 303 to the page",
          c.post("/album/share", content=b"x" * 100, headers=ADMIN_H, follow_redirects=False).headers.get("location")
          == "/album/?share=lost")

    # ------------------------------------------------ create album, add 3 items
    check("create album -> 201", r0.status_code == 201)
    r, aid, key, code = new_album(c)
    check("a second album -> 201", r.status_code == 201)
    check("same album id again -> 409", c.post("/api/album/new", json={"id": aid, "name_ct": b64u(os.urandom(40)),
          "wraps": [], "rwrap": b64u(os.urandom(60))}, headers=ADMIN_H).status_code == 409)
    check("bad device wrap shape -> 400", new_album(c, wraps=[{"device_id": "x"}])[0].status_code == 400)
    fake_wrap = {"device_id": new_id(), "sender_id": new_id(), "device_fp": "a" * 64, "eph_pub": b64u(os.urandom(32)),
                 "kem_ct": b64u(os.urandom(1088)), "wrapped_key": b64u(os.urandom(60))}
    check("a well-shaped device wrap -> 201", new_album(c, wraps=[fake_wrap])[0].status_code == 201)
    ids = []
    for data, mime, typ in ((PNG, b"image/png", "image"), (MP4, b"video/mp4", "video"), (PDF, b"application/pdf", "document")):
        rr, iid = add_item(c, aid, key, data, mime, typ)
        ids.append(iid)
        check("add %s -> 201" % typ, rr.status_code == 201)
    a = c.get("/api/album/" + aid, headers=ADMIN_H).json()
    check("album has 3 items in add order", [i["id"] for i in a["items"]] == ids)
    check("recovery code opens K_album (rwrap)",
          unseal(hkdf(code, "abyss-album/recovery/v1"), unb64u(a["rwrap"]), "abyss-album/recovery/v1|" + aid) == key)
    check("album name decrypts with K_album", unseal(key, unb64u(a["name_ct"]), "abyss-album/name/v1|" + aid)
          == b"Holiday album name")
    rr, _ = add_item(c, aid, key, PNG, b"image/png", "image", iid=ids[0])
    check("same item id again -> 409", rr.status_code == 409)
    iid = new_id()
    rr = c.post("/api/album/%s/items" % aid, content=b"x" * 100,
                headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps({"id": iid, "type": "image", "size": 50,
                                                                     "wrap": b64u(os.urandom(60))})}))
    check("an upload longer than its size -> 413, nothing kept", rr.status_code == 413
          and not any(n.startswith("i-" + iid) for n in os.listdir(os.path.join(DATA, "albums", aid))))
    check("another admin's album: 404 (not 403)", c.get("/api/album/" + new_id(), headers=ADMIN_H).status_code == 404)
    check("reorder needs every id once", c.post("/api/album/%s/order" % aid, json={"order": ids[:2]}, headers=ADMIN_H).status_code == 400)
    check("reorder -> 200", c.post("/api/album/%s/order" % aid, json={"order": ids[::-1]}, headers=ADMIN_H).status_code == 200
          and [i["id"] for i in c.get("/api/album/" + aid, headers=ADMIN_H).json()["items"]] == ids[::-1])
    c.post("/api/album/%s/order" % aid, json={"order": ids}, headers=ADMIN_H)

    # ------------------------------------------------ two links: one-time and until revoked
    rA, gA, k1A, _ = new_grant(c, aid, key, "Casey once", "once")
    rB, gB, k1B, _ = new_grant(c, aid, key, "Kim open", "open")
    tA, tB = rA.json().get("token", ""), rB.json().get("token", "")
    check("two links -> 201 with a 43-character token each", rA.status_code == 201 and rB.status_code == 201
          and len(tA) == 43 and len(tB) == 43 and tA != tB)
    check("the token is stored only as its SHA-256", tA not in open(os.path.join(DATA, "albums", aid, "album.json")).read()
          and os.path.exists(os.path.join(DATA, "album-grants", hashlib.sha256(tA.encode()).hexdigest())))
    info = c.get("/api/a/" + tA).json()
    check("link info: kind, label, 3 things, no keys", info.get("kind") == "once" and info.get("count") == 3
          and "gwrap" not in info and "proof" not in info)
    st, j, _ = view(c, tA, os.urandom(32))
    check("a wrong key (proof) -> 403 bad-key and the one-time link is NOT spent",
          st == 403 and j.get("state") == "bad-key" and c.get("/api/a/" + tA).status_code == 200)
    check("unknown token -> 410, same as dead", c.get("/api/a/" + secrets.token_urlsafe(32)).status_code == 410)
    st, jA, plains = view(c, tA, k1A)
    check("open the one-time link: all 3 items decrypt to the exact bytes", st == 200 and plains == [PNG, MP4, PDF])
    check("each item only once per view", c.get("/api/a/%s/item/%s" % (tA, ids[0]), headers=sess_h(k1A, jA)).status_code == 410)
    check("one-time link while being viewed: a second open -> 410", c.post("/api/a/%s/open" % tA, headers=proof_header(k1A)).status_code == 410)
    st, jB, plains = view(c, tB, k1B)
    check("open the until-revoked link: same 3 items", st == 200 and plains == [PNG, MP4, PDF])
    check("item fetch with no session -> 410", c.get("/api/a/%s/item/%s" % (tB, ids[0]), headers=proof_header(k1B)).status_code == 410)
    check("one-time link: passed done=1 -> burned (viewed)", c.post("/api/a/%s/passed?done=1" % tA, headers=sess_h(k1A, jA)).status_code == 200)
    g = {x["id"]: x for x in c.get("/api/album/" + aid, headers=ADMIN_H).json()["grants"]}
    check("one-time link is burned after the view, reason 'viewed'", g[gA]["state"] == "burned" and g[gA]["reasons"] == ["viewed"])
    check("burned one-time link -> 410", c.get("/api/a/" + tA).status_code == 410 and view(c, tA, k1A)[0] == 410)
    check("the album itself remains (3 items)", len(c.get("/api/album/" + aid, headers=ADMIN_H).json()["items"]) == 3)
    st, jB2, plains = view(c, tB, k1B)
    check("the other link still works after the burn", st == 200 and plains == [PNG, MP4, PDF])
    g = {x["id"]: x for x in c.get("/api/album/" + aid, headers=ADMIN_H).json()["grants"]}
    check("views counted and last viewed set", g[gB]["views"] == 2 and g[gB]["last_viewed"])

    # ------------------------------------------------ hints: one-time burns, open only ends the view
    rC, gC, k1C, _ = new_grant(c, aid, key, "Lee once", "once")
    tC = rC.json()["token"]
    st, jC, _ = view(c, tC, k1C)
    c.post("/api/a/%s/burn?reason=blur" % tC, headers=sess_h(k1C, jC))
    g = {x["id"]: x for x in c.get("/api/album/" + aid, headers=ADMIN_H).json()["grants"]}
    check("capture hint on a one-time link burns it (reason blur)", g[gC]["state"] == "burned" and g[gC]["reasons"] == ["blur"])
    st, jB3, _ = view(c, tB, k1B)
    c.post("/api/a/%s/burn?reason=printscreen" % tB, headers=sess_h(k1B, jB3))
    g = {x["id"]: x for x in c.get("/api/album/" + aid, headers=ADMIN_H).json()["grants"]}
    check("capture hint on an until-revoked link ends that view only (link still live, reason kept)",
          g[gB]["state"] == "live" and "printscreen" in g[gB]["reasons"]
          and c.get("/api/a/%s/item/%s" % (tB, ids[0]), headers=sess_h(k1B, jB3)).status_code == 410)
    check("a burn without the key -> 403", c.post("/api/a/%s/burn" % tB, headers=proof_header(os.urandom(32))).status_code == 403)

    # ------------------------------------------------ add later: an open link sees it; remove: it's gone
    rr, later = add_item(c, aid, key, LATER, b"image/png", "image")
    st, _, plains = view(c, tB, k1B)
    check("item added later: the open link sees 4, the new one decrypts", st == 200 and plains == [PNG, MP4, PDF, LATER])
    jB4 = c.post("/api/a/%s/open" % tB, headers=proof_header(k1B)).json()
    check("remove an item -> 200", c.delete("/api/album/%s/items/%s" % (aid, ids[1]), headers=ADMIN_H).status_code == 200)
    check("a view in progress cannot fetch the removed item", c.get("/api/a/%s/item/%s" % (tB, ids[1]), headers=sess_h(k1B, jB4)).status_code == 410)
    check("its ciphertext file is deleted", not os.path.exists(os.path.join(DATA, "albums", aid, "i-" + ids[1])))
    st, _, plains = view(c, tB, k1B)
    check("the next view shows the current 3", st == 200 and plains == [PNG, PDF, LATER])

    # ------------------------------------------------ revoke one: the other still works
    rD, gD, k1D, _ = new_grant(c, aid, key, "Ana open", "open")
    tD = rD.json()["token"]
    check("revoke link B -> 200", c.post("/api/album/%s/grants/%s/revoke" % (aid, gB), json={}, headers=ADMIN_H).status_code == 200)
    check("revoked link -> 410 (info and open)", c.get("/api/a/" + tB).status_code == 410 and view(c, tB, k1B)[0] == 410)
    check("revoked link's index file is gone", not os.path.exists(os.path.join(DATA, "album-grants", hashlib.sha256(tB.encode()).hexdigest())))
    st, _, plains = view(c, tD, k1D)
    check("the other link still works after the revoke", st == 200 and plains == [PNG, PDF, LATER])
    check("revoke again -> 200 already", c.post("/api/album/%s/grants/%s/revoke" % (aid, gB), json={}, headers=ADMIN_H).json().get("already"))

    # ------------------------------------------------ until a date, PIN
    rE = new_grant(c, aid, key, "past", "until", until=int(time.time()) + 5)[0]
    check("until less than a minute ahead -> 400", rE.status_code == 400)
    rE, gE, k1E, _ = new_grant(c, aid, key, "Until soon", "until", until=int(time.time()) + 120)
    tE = rE.json()["token"]
    check("until link opens before its date", view(c, tE, k1E)[0] == 200)
    with open(os.path.join(DATA, "albums", aid, "album.json")) as f:
        aj = json.load(f)
    for x in aj["grants"]:
        if x["id"] == gE:
            x["until"] = int(time.time()) - 1
    album.write_album(aj)
    check("until link after its date -> 410", c.get("/api/a/" + tE).status_code == 410 and view(c, tE, k1E)[0] == 410)
    rP, gP, k1P, pin = new_grant(c, aid, key, "PIN open", "open", pin="135790")
    tP = rP.json()["token"]
    salt = bytes.fromhex(c.get("/api/a/" + tP).json()["pin_salt"])
    wrong = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(b"000000").hex()
    right = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(b"135790").hex()
    st, j, _ = view(c, tP, k1P)
    check("PIN link without a PIN -> 403 pin-needed", st == 403 and j.get("state") == "pin-needed")
    st, j, _ = view(c, tP, k1P, wrong)
    check("wrong PIN -> 403, 4 tries left", st == 403 and j.get("tries_left") == 4)
    st, j, plains = view(c, tP, k1P, right)
    check("right PIN -> K2 released, album decrypts", st == 200 and plains == [PNG, PDF, LATER] and len(unb64u(j["k2"])) == 32)
    abyss._pin_ip_hits.clear()
    for _ in range(5):
        st, j, _ = view(c, tP, k1P, wrong)
    check("5 wrong PINs in a row burn the PIN link", st == 410 and j.get("state") == "pin-burned" and c.get("/api/a/" + tP).status_code == 410)
    aj = json.load(open(os.path.join(DATA, "albums", aid, "album.json")))
    check("burned PIN link: K2 and verifier deleted", not any("k2" in (x.get("pin") or {}) for x in aj["grants"] if x["id"] == gP))
    abyss._pin_ip_hits.clear()

    # ------------------------------------------------ audit 2026-11-24 #7: lifetime cap on wrong PINs per link
    rL, gL, k1L, _ = new_grant(c, aid, key, "PIN lifetime", "open", pin="135790")
    tL = rL.json()["token"]
    saltL = bytes.fromhex(c.get("/api/a/" + tL).json()["pin_salt"])
    wrongL = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=saltL, iterations=600000).derive(b"000000").hex()
    rightL = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=saltL, iterations=600000).derive(b"135790").hex()
    opened = []
    for _ in range(3):                      # 4 wrong then the right one, three times: 12 wrong, never 5 in a row
        abyss._pin_ip_hits.clear()
        for _ in range(4):
            view(c, tL, k1L, wrongL)
        opened.append(view(c, tL, k1L, rightL)[0])
    check("4 wrong + right, 3 times: the link still opens each time", opened == [200, 200, 200])
    abyss._pin_ip_hits.clear()
    for _ in range(2):
        st, j, _ = view(c, tL, k1L, wrongL)
    check("wrong PIN alert shows the running total", "14 wrong in all" in alerts())
    st, j, _ = view(c, tL, k1L, wrongL)
    check("the %dth wrong PIN in all burns the link" % album.PIN_LIFETIME_WRONG,
          st == 410 and j.get("state") == "pin-burned" and c.get("/api/a/" + tL).status_code == 410)
    abyss._pin_ip_hits.clear()

    # ------------------------------------------------ audit #26: an until link's end date also stops item fetches
    rU, gU, k1U, _ = new_grant(c, aid, key, "Until fetch", "until", until=int(time.time()) + 120)
    tU = rU.json()["token"]
    ro = c.post("/api/a/%s/open" % tU, headers=proof_header(k1U))
    jo = ro.json()
    aj = json.load(open(os.path.join(DATA, "albums", aid, "album.json")))
    for x in aj["grants"]:
        if x["id"] == gU:
            x["until"] = int(time.time()) - 1
    album.write_album(aj)
    rI = c.get("/api/a/%s/item/%s" % (tU, jo["items"][0]["id"]), headers=sess_h(k1U, jo))
    check("until link: an item fetch after the end date (same session) -> 410", ro.status_code == 200 and rI.status_code == 410)

    # ------------------------------------------------ audit #8c: JSON bodies must say application/json
    rT = c.post("/api/album/new", content=json.dumps({"id": new_id()}), headers=dict(ADMIN_H, **{"Content-Type": "text/plain"}))
    check("album create with a text/plain body -> 400", rT.status_code == 400)
    rS = c.post("/api/album/new", json={"id": new_id()}, headers=dict(ADMIN_H, Origin="https://jellyfin.example.test"))
    check("album create from a sibling Origin -> 403", rS.status_code == 403)

    # ------------------------------------------------ sweep: a one-time view that never reports times out and burns
    rT, gT, k1T, _ = new_grant(c, aid, key, "Timeout", "once")
    tT = rT.json()["token"]
    view(c, tT, k1T)
    out = album.sweep(time.time() + album.SESSION_TTL + 5)
    g = {x["id"]: x for x in c.get("/api/album/" + aid, headers=ADMIN_H).json()["grants"]}
    check("sweep: a one-time view past 30 min burns (timeout)", out["timeouts"] >= 1 and g[gT]["state"] == "burned"
          and g[gT]["reasons"] == ["timeout"])

    # ------------------------------------------------ stream only album (fake member)
    member = {"state": "idle"}
    calls = []

    class FakeMember(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _out(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            self._out(200, {"state": member["state"]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            calls.append((self.path, body))
            if self.path == "/start":
                member["state"] = "busy"
                return self._out(200, {"ws_user": "rb", "ws_pass": "x", "ws_port": 1})
            member["state"] = "idle"
            self._out(200, {"ok": True})

    fm = HTTPServer(("127.0.0.1", 0), FakeMember)
    threading.Thread(target=fm.serve_forever, daemon=True).start()
    abyss.RB_API_PORT = fm.server_port
    abyss.rb_members = lambda: ["127.0.0.1"]
    mc = TestClient(abyss.app, client=("10.251.31.7", 4000), headers={"Origin": "http://abyss:8300"})
    r, said, skey, _ = new_album(c, stream=True)
    rr, _ = add_item(c, said, skey, PDF, b"application/pdf", "document")
    check("stream album refuses a PDF", rr.status_code == 400)
    rr, siid = add_item(c, said, skey, PNG, b"image/png", "image")
    rS, gS, k1S, _ = new_grant(c, said, skey, "Stream once", "once")
    tS = rS.json()["token"]
    check("stream album: a browser /open -> 403 stream-only, link not spent",
          view(c, tS, k1S)[0] == 403 and c.get("/api/a/" + tS).status_code == 200)
    big = c.post("/api/a/%s/stream" % tS, content=(x for x in [b'{"k": "' + b"a" * 70000, b'"}']),
                 headers=proof_header(k1S))
    check("a chunked body over 64 KB (no Content-Length) -> 400, link not spent",
          big.status_code == 400 and c.get("/api/a/" + tS).status_code == 200)
    r = c.post("/api/a/%s/stream" % tS, json={"k": b64u(k1S), "w": 800, "h": 600}, headers=proof_header(k1S))
    st = [x for x in calls if x[0] == "/start"][-1][1]
    check("stream: 200, the member gets a 22-char alias + K1, the recipient gets no session",
          r.status_code == 200 and len(st["id"]) == 22 and st["key"] == b64u(k1S) and "sid" not in r.json())
    alias, rbt = st["id"], st["rb"]
    check("/v/<alias> serves the album viewer", b"aview.js" in c.get("/v/" + alias).content)
    check("an outside peer cannot use the alias", c.post("/api/a/%s/open?rb=%s" % (alias, rbt)).status_code == 410)
    mo = mc.post("/api/a/%s/open?rb=%s" % (alias, rbt))
    check("the member's /open gets the session once", mo.status_code == 200 and mo.json()["items"][0]["id"] == siid
          and mc.post("/api/a/%s/open?rb=%s" % (alias, rbt)).status_code == 410)
    mi = mc.get("/api/a/%s/item/%s?rb=%s" % (alias, siid, rbt), headers={"X-Abyss-Session": mo.json()["sid"]})
    check("the member fetches the ciphertext", mi.status_code == 200 and b"ALBUM-PHOTO" not in mi.content)
    check("the recipient cannot fetch ciphertext even with a proof", c.get("/api/a/%s/item/%s" % (tS, siid),
          headers=proof_header(k1S)).status_code in (403, 410))
    check("stream one-time link: a second /stream -> 410", c.post("/api/a/%s/stream" % tS, json={"k": b64u(k1S)},
          headers=proof_header(k1S)).status_code == 410)
    c.post("/api/a/%s/burn?reason=hidden" % tS, headers=proof_header(k1S))
    for _ in range(50):
        if any(x[0] == "/stop" for x in calls):
            break
        time.sleep(0.05)
    g = {x["id"]: x for x in c.get("/api/album/" + said, headers=ADMIN_H).json()["grants"]}
    check("stream: the recipient's hint burns the one-time link and stops the member",
          g[gS]["state"] == "burned" and any(x[0] == "/stop" for x in calls))

    # ------------------------------------------------ the store holds no plaintext, no keys, no tokens
    blob = b""
    for root, _, files in os.walk(DATA):
        for f in files:
            blob += open(os.path.join(root, f), "rb").read()
    check("server store: no plaintext marker (photo, video, PDF, name)", not any(m in blob for m in MARKERS))
    secrets_ = [key, k1A, k1B, k1D, code, skey, k1S]
    check("server store: no K_album, link key or recovery code (raw or base64url)",
          not any(s in blob or b64u(s).encode() in blob for s in secrets_))
    check("server store: no token", not any(t.encode() in blob for t in (tA, tB, tD, tS)))
    al = alerts()
    check("alerts: opened, burned, revoked lines", "was opened" in al and "was burned: viewed to the end" in al
          and "was revoked" in al and "blur" in al)
    check("alerts: no token, no PIN, no key, no email", not any(x in al for x in (tA, tB, "135790", b64u(k1A), ADMIN)))

    # ------------------------------------------------ T1033 B9: pruning keeps live views, drops index files
    keep_max = album.MAX_GRANTS
    album.MAX_GRANTS = 3
    try:
        _, paid, pkey, _ = new_album(c, "Prune album")
        add_item(c, paid, pkey, b"prune-bytes", b"image/png", "image")
        r1, pg1, pk1, _ = new_grant(c, paid, pkey, "viewer", "once")
        r2, pg2, _, _ = new_grant(c, paid, pkey, "revoked", "open")
        r3, _, _, _ = new_grant(c, paid, pkey, "still live", "open")
        pt1, pt2 = r1.json()["token"], r2.json()["token"]
        st, pj, _ = view(c, pt1, pk1)                       # once link: view in progress (session live)
        c.post("/api/album/%s/grants/%s/revoke" % (paid, pg2), headers=ADMIN_H)
        ix2 = os.path.join(album.GRANT_IX, album._sha(pt2))
        # Revoke already drops its own index file; an "until" row that expired keeps it until the sweep. Put it
        # back to stand for that case (the prune must drop it, or it is orphaned for good).
        album._ix_write(album._sha(pt2), paid, pg2)
        check("B9 setup: view open, ended row has its index file", st == 200 and os.path.exists(ix2), str(st))
        r4, _, _, _ = new_grant(c, paid, pkey, "fourth", "open")
        gids = [g["id"] for g in album.read_album(paid)["grants"]]
        check("B9: 4th link at MAX 3 -> 201, revoked row pruned, viewing row kept",
              r4.status_code == 201 and pg2 not in gids and pg1 in gids, str(r4.status_code))
        check("B9: pruned row's index file is gone", not os.path.exists(ix2))
        r5, _, _, _ = new_grant(c, paid, pkey, "fifth", "open")
        check("B9: only a viewing row is ended -> 429, nothing cut", r5.status_code == 429
              and pg1 in [g["id"] for g in album.read_album(paid)["grants"]], str(r5.status_code))
    finally:
        album.MAX_GRANTS = keep_max

    # ------------------------------------------------ delete album: every link dies
    check("delete album -> 200", c.delete("/api/album/" + aid, headers=ADMIN_H).status_code == 200)
    check("its links -> 410 and the folder is gone", c.get("/api/a/" + tD).status_code == 410
          and not os.path.exists(os.path.join(DATA, "albums", aid)))

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
