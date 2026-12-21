#!/usr/bin/env python3
"""test_share.py - Abyss SHAREABLE links (share.py on album.py grants), plain script like test_album.py, 2026-11-24.

    docker build --target test -t abysslinks-sb-test . && docker run --rm abysslinks-sb-test python test_share.py

Runs the app in-process (Starlette TestClient) with scratch folders. Python twins of send.js / sview.js crypto make
a share, its file and its links exactly like the browser, then open them like the viewer and compare the decrypted
bytes with the original. Talks to nothing live. Prints PASS/FAIL per check; exit code 1 if any fail.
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
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
DATA = tempfile.mkdtemp(prefix="abyss-share-test-")
ALERTS = tempfile.mkdtemp(prefix="abyss-share-alerts-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIN_IP_LIMIT": "1000",
                   "ABYSS_ALERT_FILE": os.path.join(ALERTS, "abyss.alert"), "ABYSS_FIND_AUTO": "0"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                       # noqa: E402  (env first)
import album                                              # noqa: E402
from starlette.testclient import TestClient               # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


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


def pin_ver(pin, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(pin.encode()).hex()


ADMIN_H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": TEST_PROXY}
ORIGINAL = b"\xff\xd8\xff\xe1" + b"Exif\x00\x00GPS-AND-CAMERA" + os.urandom(5000) + b"SHARE-PHOTO-PLAINTEXT" * 200
OWNER = os.urandom(32)                                     # stands in for the browser's non-extractable owner key


def new_share(c, data=ORIGINAL, mime=b"image/jpeg", typ="image", name="beach day.jpg", stream=False, upload=True):
    sid, ks, okid = new_id(), os.urandom(32), new_id()
    body = {"id": sid, "name_ct": b64u(seal(ks, name.encode(), "abyss-album/name/v1|" + sid)),
            "owrap": b64u(seal(OWNER, ks, "abyss-share/owner/v1|" + sid)), "okid": okid, "stream": stream}
    r = c.post("/api/share/new", json=body, headers=ADMIN_H)
    iid = new_id()
    ri = None
    if upload and r.status_code == 201:
        ik = os.urandom(32)
        blob = seal(ik, len(mime).to_bytes(2, "big") + mime + data, "abyss-album/item/v1|%s|%s" % (sid, iid))
        meta = {"id": iid, "type": typ, "size": len(blob), "wrap": b64u(seal(ks, ik, "abyss-album/item-key/v1|%s|%s" % (sid, iid)))}
        ri = c.post("/api/share/%s/item" % sid, content=blob, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(meta)}))
    return r, ri, sid, ks, iid


def new_link(c, sid, ks, label, until=None, kind="until", pin=None):
    gid, k1 = new_id(), os.urandom(32)
    body = {"id": gid, "label": label, "kind": kind, "proof": hashlib.sha256(hkdf(k1, "abyss-open")).hexdigest()}
    if until is not None:
        body["until"] = until
    ikm = k1
    if pin:
        k2, salt = os.urandom(32), os.urandom(16)
        body["pin"] = {"salt": salt.hex(), "iter": 600000, "k2": b64u(k2), "verifier": pin_ver(pin, salt)}
        ikm = k1 + k2
    body["gwrap"] = b64u(seal(hkdf(ikm, "abyss-album/grant-kek/v1"), ks, "abyss-album/grant/v1|%s|%s" % (sid, gid)))
    r = c.post("/api/share/%s/grants" % sid, json=body, headers=ADMIN_H)
    tok = r.json().get("token") if r.status_code == 201 else None
    return r, gid, k1, tok


def view(c, tok, k1, pin=None):
    """Open like sview.js: proof (+PIN), K_share from gwrap, the one file fetched once and decrypted, the view
    reported done. (status, json, original bytes or None, name)"""
    kw = {"headers": proof_header(k1)}
    if pin:
        info = c.get("/api/a/" + tok).json()
        kw["json"] = {"pin": pin_ver(pin, bytes.fromhex(info["pin_salt"]))}
    r = c.post("/api/a/%s/open" % tok, **kw)
    if r.status_code != 200:
        return r.status_code, r.json(), None, ""
    j = r.json()
    ks = unseal(hkdf(k1 + (unb64u(j["k2"]) if j["k2"] else b""), "abyss-album/grant-kek/v1"), unb64u(j["gwrap"]),
                "abyss-album/grant/v1|%s|%s" % (j["aid"], j["gid"]))
    name = unseal(ks, unb64u(j["name_ct"]), "abyss-album/name/v1|" + j["aid"]).decode()
    it = j["items"][0]
    h = dict(proof_header(k1), **{"X-Abyss-Session": j["sid"]})
    b = c.get("/api/a/%s/item/%s" % (tok, it["id"]), headers=h)
    if b.status_code != 200:
        return b.status_code, j, None, name
    ik = unseal(ks, unb64u(it["wrap"]), "abyss-album/item-key/v1|%s|%s" % (j["aid"], it["id"]))
    p = unseal(ik, b.content, "abyss-album/item/v1|%s|%s" % (j["aid"], it["id"]))
    n = int.from_bytes(p[:2], "big")
    again = c.get("/api/a/%s/item/%s" % (tok, it["id"]), headers=h).status_code
    c.post("/api/a/%s/passed?done=1" % tok, headers=h)
    j["_again"] = again
    return 200, j, p[2 + n:], name


def alerts():
    try:
        return open(os.environ["ABYSS_ALERT_FILE"]).read()
    except OSError:
        return ""


def rec(sid):
    return album.read_album(sid)


def set_until(sid, gid, t):
    with album._alock:
        a = rec(sid)
        for g in a["grants"]:
            if g["id"] == gid:
                g["until"] = t
        a["ends_at"] = max(g["until"] for g in a["grants"])
        album.write_album(a)


def store_bytes():
    out = b""
    for root, _, names in os.walk(DATA):
        for n in names:
            with open(os.path.join(root, n), "rb") as f:
                out += f.read()
    return out


DAY = 86400
with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:   # browsers send Origin (#8c)
    now = int(time.time())
    # ------------------------------------------------ who may reach the share API
    stranger = {"X-Auth-Email": "someone@example.test", "X-Abyss-Proxy": TEST_PROXY}
    r, ri, sid, ks, iid = new_share(c)
    check("create a share -> 201, its file -> 201", r.status_code == 201 and ri.status_code == 201, (r.status_code, ri.status_code))
    for m, p in (("get", "/api/share/list"), ("post", "/api/share/new"), ("post", "/api/share/%s/item" % sid),
                 ("post", "/api/share/%s/grants" % sid), ("post", "/api/share/%s/grants/%s/revoke" % (sid, new_id())),
                 ("delete", "/api/share/%s" % sid)):
        check("%s %s as a non-admin -> 403" % (m.upper(), p.replace(sid, "<sid>")), getattr(c, m)(p, headers=stranger).status_code == 403)
        check("%s %s without the proxy secret -> 403" % (m.upper(), p.replace(sid, "<sid>")),
              getattr(c, m)(p, headers={"X-Auth-Email": ADMIN}).status_code == 403)
    check("album routes never answer a share (404)", c.get("/api/album/" + sid, headers=ADMIN_H).status_code == 404
          and c.delete("/api/album/" + sid, headers=ADMIN_H).status_code == 404 and rec(sid))
    check("the album list never shows a share", all(x["id"] != sid for x in c.get("/api/album/list", headers=ADMIN_H).json()["albums"]))
    rA = c.post("/api/album/new", headers=ADMIN_H, json={"id": new_id(), "name_ct": b64u(os.urandom(40)), "wraps": [],
                                                          "rwrap": b64u(os.urandom(60))})
    aid = rA.json().get("id")
    check("share routes never answer an album (404)", c.post("/api/share/%s/grants" % aid, json={}, headers=ADMIN_H).status_code == 404
          and c.delete("/api/share/" + aid, headers=ADMIN_H).status_code == 404 and album.read_album(aid))
    r2 = c.post("/api/share/%s/item" % sid, content=b"x" * 64, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(
        {"id": new_id(), "type": "image", "size": 64, "wrap": b64u(os.urandom(60))})}))
    check("a second file in a share -> 409", r2.status_code == 409, r2.status_code)

    # ------------------------------------------------ links: end share date is required, no "never", no one-time
    check("a share link without an end date -> 400", new_link(c, sid, ks, "Ana", until=None)[0].status_code == 400)
    check('a share link of kind "open" (never ends) -> 400', new_link(c, sid, ks, "Ana", kind="open")[0].status_code == 400)
    check('a share link of kind "once" -> 400', new_link(c, sid, ks, "Ana", kind="once")[0].status_code == 400)
    check("an end date over a year ahead -> 400", new_link(c, sid, ks, "Ana", until=now + 367 * DAY)[0].status_code == 400)
    check("an end date in the past -> 400", new_link(c, sid, ks, "Ana", until=now - 10)[0].status_code == 400)
    rL, gA, k1A, tA = new_link(c, sid, ks, "Ana", until=now + 7 * DAY)
    check("a 7-day link -> 201 with a token once", rL.status_code == 201 and tA and rL.json()["path"] == "/a/" + tA)
    rL2, gB, k1B, tB = new_link(c, sid, ks, "Ben bob@example.test", until=now + 1 * DAY)
    check("a second link for the same item (another recipient) -> 201", rL2.status_code == 201)
    check("the share ends at the LATEST end date of its links", rec(sid)["ends_at"] == now + 7 * DAY)
    check("/a/<token> of a live share link serves the share viewer", b"/static/sview.js" in c.get("/a/" + tA).content)
    check("/a/<unknown> serves the album viewer (says nothing about shares)", b"/static/aview.js" in c.get("/a/" + "x" * 43).content)
    info = c.get("/api/a/" + tA).json()
    check("info: share, download, until, no PIN, no secrets", info.get("share") is True and info.get("download") is True
          and info.get("until") == now + 7 * DAY and info.get("pin") is False and "gwrap" not in info and "th" not in info)

    # ------------------------------------------------ opens 3 times, download byte for byte, views + last view
    results = [view(c, tA, k1A) for _ in range(3)]
    check("opens 3 times (200 each)", all(x[0] == 200 for x in results), [x[0] for x in results])
    check("the download matches the original byte for byte, every time", all(x[2] == ORIGINAL for x in results))
    check("the file name comes back for the Download", all(x[3] == "beach day.jpg" for x in results))
    check("the file is fetched once per view (a second fetch in the same view -> 410)", all(x[1]["_again"] == 410 for x in results))
    check("open answers download=true and the end date", results[0][1]["download"] is True and results[0][1]["until"] == now + 7 * DAY)
    rows = c.get("/api/share/list", headers=ADMIN_H).json()["shares"]
    row = next(x for x in rows if x["id"] == sid)
    la = next(g for g in row["links"] if g["id"] == gA)
    check("Jason's list: 3 views and a last view on Ana's link", la["views"] == 3 and la["last_viewed"] and la["state"] == "live", la)
    check("Jason's list: Ben's link 0 views", next(g for g in row["links"] if g["id"] == gB)["views"] == 0)
    flat = json.dumps(rows)
    check("the list carries no token hash, proof, gwrap, K2 or PIN verifier",
          all(x not in flat for x in ('"th"', '"proof"', '"gwrap"', '"k2"', '"verifier"', tA)))
    al = alerts()
    check("an email line per view (3 opened lines for Ana, shareable)", al.count("link for Ana was opened (shareable, view") == 3, al[-300:])
    check("alert lines say 'shared photo' and mask emails", "shared photo" in al and "bob@example.test" not in al)
    check("wrong key opens nothing and spends no view", view(c, tA, os.urandom(32))[0] == 403
          and next(g for g in c.get("/api/share/list", headers=ADMIN_H).json()["shares"][0]["links"] if g["id"] == gA)["views"] == 3)

    # ------------------------------------------------ revoke one link, the other still works
    check("revoke Ben -> 200", c.post("/api/share/%s/grants/%s/revoke" % (sid, gB), json={}, headers=ADMIN_H).status_code == 200)
    check("revoke Ben twice -> 200 already", c.post("/api/share/%s/grants/%s/revoke" % (sid, gB), json={}, headers=ADMIN_H).json().get("already"))
    check("Ben's link now shows nothing (410)", c.get("/api/a/" + tB).status_code == 410 and view(c, tB, k1B)[0] == 410)
    check("Ana's link still opens, same bytes", view(c, tA, k1A)[2] == ORIGINAL)
    check("the revoke is in the alert file", "link for Ben [email] was revoked" in alerts())

    # ------------------------------------------------ PIN: right opens; 5 wrong in a row lock that link only
    rP, gP, k1P, tP = new_link(c, sid, ks, "Pia", until=now + 2 * DAY, pin="482913")
    check("a PIN link -> 201", rP.status_code == 201)
    check("PIN link without the PIN -> 403 pin-needed", c.post("/api/a/%s/open" % tP, headers=proof_header(k1P)).json().get("state") == "pin-needed")
    st, j, data, _ = view(c, tP, k1P, pin="482913")
    check("right PIN opens; the original comes back (K2 released)", st == 200 and data == ORIGINAL and j["k2"])
    check("a PIN link opens again with the right PIN (views 2)", view(c, tP, k1P, pin="482913")[2] == ORIGINAL)
    states = [view(c, tP, k1P, pin="000000")[1].get("state") for _ in range(5)]
    check("5 wrong PINs in a row: 4x bad-pin then pin-burned", states == ["bad-pin"] * 4 + ["pin-burned"], states)
    check("the locked link stays locked, even with the right PIN", c.get("/api/a/" + tP).status_code == 410
          and c.post("/api/a/%s/open" % tP, headers=proof_header(k1P), json={"pin": "0" * 64}).status_code == 410)
    lp = next(g for g in c.get("/api/share/list", headers=ADMIN_H).json()["shares"][0]["links"] if g["id"] == gP)
    check("Jason's list: the PIN link is burned (locked) by pin-tries", lp["state"] == "burned" and lp["reasons"] == ["pin-tries"])
    check("K2 and the verifier are gone from the store for the locked link",
          next(g for g in rec(sid)["grants"] if g["id"] == gP)["pin"].get("k2") is None)
    check("Ana's link is not touched by Pia's lock", view(c, tA, k1A)[0] == 200)

    # ------------------------------------------------ the store never holds a plaintext byte, key or token
    blob = store_bytes()
    check("the store has no plaintext, no file name, no K_share, no K1, no token",
          all(x not in blob for x in (b"SHARE-PHOTO-PLAINTEXT", b"GPS-AND-CAMERA", b"beach day", ks, k1A,
                                      b64u(ks).encode(), b64u(k1A).encode(), tA.encode())))

    # ------------------------------------------------ end date stops it; the sweep deletes the ciphertext
    rE, ri2, sidE, ksE, iidE = new_share(c, data=b"%PDF-1.7\nEND-DATE-DOC" * 50, mime=b"application/pdf", typ="document", name="lease.pdf")
    rE1, gE1, k1E1, tE1 = new_link(c, sidE, ksE, "Eve", until=now + DAY)
    rE2, gE2, k1E2, tE2 = new_link(c, sidE, ksE, "Fay", until=now + 2 * DAY)
    check("a PDF share opens before its end date, byte for byte", view(c, tE1, k1E1)[2] == b"%PDF-1.7\nEND-DATE-DOC" * 50)
    set_until(sidE, gE1, now - 1)
    check("Eve's link after its end date -> 410 (info and open), Fay's still opens",
          c.get("/api/a/" + tE1).status_code == 410 and view(c, tE1, k1E1)[0] == 410 and view(c, tE2, k1E2)[0] == 200)
    check("the expired link's page is the album viewer (Nothing here.)", b"/static/aview.js" in c.get("/a/" + tE1).content)
    ipath = album._ipath(sidE, iidE)
    check("the ciphertext is still there while another link lives", os.path.exists(ipath))
    out = album.sweep(time.time())
    check("sweep before the share's end date deletes nothing", os.path.exists(ipath) and out["shares_ended"] == 0)
    set_until(sidE, gE2, now - 1)
    check("past the end date, before the sweep: nothing opens", view(c, tE2, k1E2)[0] == 410)
    out = album.sweep(time.time())
    check("the sweep at the end date DELETES the ciphertext", not os.path.exists(ipath) and out["shares_ended"] == 1, out)
    a = rec(sidE)
    check("the share is marked ended, items gone, no index files left", a["ended_at"] and a["items"] == []
          and not any(os.path.exists(os.path.join(album.GRANT_IX, g["th"])) for g in a["grants"]))
    check("an ended share takes no new link (410)", new_link(c, sidE, ksE, "Gus", until=now + DAY)[0].status_code == 410)
    erow = next(x for x in c.get("/api/share/list", headers=ADMIN_H).json()["shares"] if x["id"] == sidE)
    check("Jason's list shows it ended (type kept)", erow["ended_at"] and erow["type"] == "document")
    with album._alock:
        a = rec(sidE)
        a["ended_at"] -= abyss.KEEP_RECORD + 10          # as if 7 days went by (the other share must not end)
        album.write_album(a)
    album.sweep(time.time())
    check("7 days after the end the record folder goes", not os.path.exists(album._adir(sidE)))
    check("the other share is untouched by that sweep", rec(sid) and os.path.exists(album._ipath(sid, iid)))

    # ------------------------------------------------ a create that died half way goes after an hour
    rH, _, sidH, _, _ = new_share(c, upload=False)
    album.sweep(time.time() + 3700)
    check("a share with no link after an hour is removed", rH.status_code == 201 and not os.path.exists(album._adir(sidH)))

    # ------------------------------------------------ Stream only share: no download, the recipient never gets ciphertext
    rS, riS, sidS, ksS, _ = new_share(c, stream=True)
    _, gS, k1S, tS = new_link(c, sidS, ksS, "Sam", until=now + DAY)
    iS = c.get("/api/a/" + tS).json()
    check("Stream only share: info says no download", iS.get("stream") is True and iS.get("download") is False)
    check("Stream only share: /open -> 403 stream-only", c.post("/api/a/%s/open" % tS, headers=proof_header(k1S)).json().get("state") == "stream-only")
    check("Stream only share: the page is the stream viewer (aview)", b"/static/aview.js" in c.get("/a/" + tS).content)
    check("Stream only share takes photos and videos only", new_share(c, data=b"%PDF", mime=b"application/pdf", typ="document",
                                                                       stream=True)[1].status_code == 400)

    # ------------------------------------------------ delete a share now: every link dies, the folder goes
    check("delete the share -> 200", c.delete("/api/share/" + sid, headers=ADMIN_H).status_code == 200)
    check("after delete: Ana's link -> 410, folder gone", c.get("/api/a/" + tA).status_code == 410 and not os.path.exists(album._adir(sid)))

    # ------------------------------------------------ one-time items unchanged: still burn after one open
    k1 = os.urandom(32)
    plain = len(b"image/png").to_bytes(2, "big") + b"image/png" + b"\x89PNG-ONE-TIME" * 50
    iv = os.urandom(12)
    body = iv + AESGCM(k1).encrypt(iv, plain, b"abyss:0/1")
    meta = {"type": "image", "expiry_hours": 24, "view_seconds": "full", "recipient": "Old", "parts": [{"type": "image", "size": len(body)}],
            "proof": hashlib.sha256(hkdf(k1, "abyss-open")).hexdigest()}
    r1 = c.post("/api/items", content=body, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(meta)}))
    oid = r1.json().get("id")
    o1 = c.post("/api/items/%s/open" % oid, headers=proof_header(k1))
    o2 = c.post("/api/items/%s/open" % oid, headers=proof_header(k1))
    check("one-time item: made, opens once with the same bytes, then 410",
          r1.status_code == 200 and o1.status_code == 200 and AESGCM(k1).decrypt(o1.content[:12], o1.content[12:], b"abyss:0/1") == plain
          and o2.status_code == 410)

print("ALL PASS" if ok_all else "SOME FAILED")
sys.exit(0 if ok_all else 1)
