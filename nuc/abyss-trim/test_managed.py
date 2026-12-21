#!/usr/bin/env python3
"""test_managed.py - Abyss MANAGED SHARES (managed.py on album.py records + grants), plain script, 2026-11-24.

    docker build --target test -t abyss-shares-test . && docker run --rm abyss-shares-test python test_managed.py

Runs the app in-process (Starlette TestClient) with scratch folders. Python twins of shares.js / sview.js crypto make
a named item, its versions and its links exactly like the browser, then open them like the viewer. Checks: admin
gate, unique names, versions (follow vs pinned, last delivered), per-link limits (views, downloads, end date, no
end), CONCURRENCY (parallel opens and downloads never pass a limit), view-only and Download-only rules, Guest links
(caps, stricter rate limit, label), loans (end, version returned = ciphertext swept), revoke, PIN, part_seconds
choices, alerts (no token/PIN/email), the store holds no plaintext. Talks to nothing live. PASS/FAIL per check.
"""
import base64
import concurrent.futures as cf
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
DATA = tempfile.mkdtemp(prefix="abyss-managed-test-")
ALERTS = tempfile.mkdtemp(prefix="abyss-managed-alerts-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIN_IP_LIMIT": "1000",
                   "ABYSS_GUEST_IP_LIMIT": "100000", "ABYSS_ALERT_FILE": os.path.join(ALERTS, "abyss.alert"),
                   "ABYSS_FIND_AUTO": "0"})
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
DAY = 86400


def new_item(c, name):
    mid, km = new_id(), os.urandom(32)
    r = c.post("/api/managed/new", headers=ADMIN_H, json={
        "id": mid, "name": name, "wraps": [], "rwrap": b64u(seal(os.urandom(32), km, "abyss-album/recovery/v1|" + mid))})
    return r, mid, km


def add_version(c, mid, km, data, fname="guide.pdf", mime=b"application/pdf", typ="document"):
    vid, kv = new_id(), os.urandom(32)
    blob = seal(kv, len(mime).to_bytes(2, "big") + mime + data, "abyss-album/item/v1|%s|%s" % (mid, vid))
    meta = {"id": vid, "type": typ, "size": len(blob),
            "wrap": b64u(seal(km, kv, "abyss-album/item-key/v1|%s|%s" % (mid, vid))),
            "name_ct": b64u(seal(km, fname.encode(), "abyss-managed/vname/v1|%s|%s" % (mid, vid)))}
    r = c.post("/api/managed/%s/versions" % mid, content=blob, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(meta)}))
    return r, vid


def new_link(c, mid, km, label="Ana", mode="download", version=None, kind="until", until=None, max_views=None,
             max_downloads=None, zip_=False, guest=False, loan=False, pin=None):
    gid, k1 = new_id(), os.urandom(32)
    body = {"id": gid, "label": label, "kind": kind, "mode": mode, "version": version, "max_views": max_views,
            "max_downloads": max_downloads, "zip": zip_, "guest": guest, "loan": loan,
            "proof": hashlib.sha256(hkdf(k1, "abyss-open")).hexdigest()}
    if kind == "until":
        body["until"] = until or int(time.time()) + 7 * DAY
    ikm = k1
    if pin:
        k2, salt = os.urandom(32), os.urandom(16)
        body["pin"] = {"salt": salt.hex(), "iter": 600000, "k2": b64u(k2), "verifier": pin_ver(pin, salt)}
        ikm = k1 + k2
    body["gwrap"] = b64u(seal(hkdf(ikm, "abyss-album/grant-kek/v1"), km, "abyss-album/grant/v1|%s|%s" % (mid, gid)))
    r = c.post("/api/managed/%s/grants" % mid, json=body, headers=ADMIN_H)
    return r, gid, k1, (r.json().get("token") if r.status_code == 201 else None)


def open_(c, tok, k1, pin=None):
    kw = {"headers": proof_header(k1)}
    if pin:
        info = c.get("/api/a/" + tok).json()
        kw["json"] = {"pin": pin_ver(pin, bytes.fromhex(info["pin_salt"]))}
    return c.post("/api/a/%s/open" % tok, **kw)


def decrypt(j, k1, blob, iid=None):
    km = unseal(hkdf(k1 + (unb64u(j["k2"]) if j["k2"] else b""), "abyss-album/grant-kek/v1"), unb64u(j["gwrap"]),
                "abyss-album/grant/v1|%s|%s" % (j["aid"], j["gid"]))
    it = j["items"][0] if iid is None else next(i for i in j["items"] if i["id"] == iid)
    kv = unseal(km, unb64u(it["wrap"]), "abyss-album/item-key/v1|%s|%s" % (j["aid"], it["id"]))
    p = unseal(kv, blob, "abyss-album/item/v1|%s|%s" % (j["aid"], it["id"]))
    name = unseal(km, unb64u(j["name_ct"]), j["name_aad"]).decode() if j.get("name_ct") else ""
    return p[2 + int.from_bytes(p[:2], "big"):], name


def sess_h(k1, j):
    return dict(proof_header(k1), **{"X-Abyss-Session": j["sid"]})


def download(c, tok, k1, j):
    return c.post("/api/a/%s/download" % tok, headers=sess_h(k1, j))


def alerts():
    try:
        return open(os.environ["ABYSS_ALERT_FILE"]).read()
    except OSError:
        return ""


def rec(mid):
    return album.read_album(mid)


def grant(mid, gid):
    return album._grant(rec(mid), gid)


def store_bytes():
    out = b""
    for root, _, names in os.walk(DATA):
        for n in names:
            with open(os.path.join(root, n), "rb") as f:
                out += f.read()
    return out


V1 = b"%PDF-1.4 VERSION-ONE-PLAINTEXT " + os.urandom(3000)
V2 = b"%PDF-1.4 VERSION-TWO-PLAINTEXT " + os.urandom(3000)
V3 = b"%PDF-1.4 VERSION-THREE-PLAINTEXT " + os.urandom(3000)

with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:
    # ------------------------------------------------ who may reach Jason's routes
    r, mid, km = new_item(c, "guide")
    check("make named item 'guide' -> 201", r.status_code == 201, r.status_code)
    stranger = {"X-Auth-Email": "someone@example.test", "X-Abyss-Proxy": TEST_PROXY}
    for m, p in (("get", "/shares"), ("get", "/api/managed/list"), ("post", "/api/managed/new"),
                 ("post", "/api/managed/%s/versions" % mid), ("post", "/api/managed/%s/grants" % mid),
                 ("post", "/api/managed/%s/settings" % mid), ("post", "/api/managed/%s/wraps" % mid),
                 ("post", "/api/managed/%s/grants/%s/revoke" % (mid, new_id())), ("delete", "/api/managed/" + mid)):
        check("%s %s as a non-admin -> 403" % (m.upper(), p.replace(mid, "<mid>")), getattr(c, m)(p, headers=stranger).status_code == 403)
        check("%s %s without the proxy secret -> 403" % (m.upper(), p.replace(mid, "<mid>")),
              getattr(c, m)(p, headers={"X-Auth-Email": ADMIN}).status_code == 403)
    pg = c.get("/shares", headers=ADMIN_H)
    check("/shares page for Jason, COOP allows the keyring popup",
          pg.status_code == 200 and pg.headers.get("cross-origin-opener-policy") == "same-origin-allow-popups"
          and "@@KEYRING_ORIGIN@@" not in pg.text)
    check("a second 'guide' -> 409 (names are unique)", new_item(c, "guide")[0].status_code == 409)
    check("bad names -> 400", all(new_item(c, n)[0].status_code == 400 for n in ("", "gu_de", "a b", "-x", "x" * 33, "<b>")))
    check("album and share routes never answer a named item (404)",
          c.get("/api/album/" + mid, headers=ADMIN_H).status_code == 404
          and c.delete("/api/share/" + mid, headers=ADMIN_H).status_code == 404 and rec(mid))
    check("the album list never shows a named item",
          all(x["id"] != mid for x in c.get("/api/album/list", headers=ADMIN_H).json()["albums"]))
    check("a link before any version -> 409", new_link(c, mid, km)[0].status_code == 409)

    # ------------------------------------------------ versions
    r1, v1 = add_version(c, mid, km, V1, "guide-v1.pdf")
    check("version 1 -> 201, numbered 1", r1.status_code == 201 and album._item(rec(mid), v1)["n"] == 1)
    rbad = c.post("/api/managed/%s/versions" % mid, content=b"x" * 64, headers=dict(ADMIN_H, **{"X-Abyss-Meta": json.dumps(
        {"id": new_id(), "type": "document", "size": 64, "wrap": b64u(os.urandom(60))})}))
    check("a version without its encrypted file name -> 400", rbad.status_code == 400, rbad.status_code)

    # follow vs pinned
    _, gf, kf, tf = new_link(c, mid, km, "Follower", max_downloads=None)
    _, gp, kp, tp = new_link(c, mid, km, "Pinned", version=v1)
    r2, v2 = add_version(c, mid, km, V2, "guide-v2.pdf")
    check("version 2 -> 201, numbered 2", r2.status_code == 201 and album._item(rec(mid), v2)["n"] == 2)
    jf = open_(c, tf, kf).json()
    df = download(c, tf, kf, jf)
    plain, name = decrypt(jf, kf, df.content)
    check("a follow link gets the NEWEST version (v2), byte for byte, its own file name",
          df.status_code == 200 and plain == V2 and name == "guide-v2.pdf" and jf["version"] == 2, df.status_code)
    jp = open_(c, tp, kp).json()
    dp = download(c, tp, kp, jp)
    plain, name = decrypt(jp, kp, dp.content)
    check("a pinned link gets ITS version (v1), byte for byte", dp.status_code == 200 and plain == V1
          and name == "guide-v1.pdf" and jp["version"] == 1 and jp["pinned"])
    lst = c.get("/api/managed/list", headers=ADMIN_H).json()["items"]
    row = next(x for x in lst if x["id"] == mid)
    lk = {x["id"]: x for x in row["links"]}
    check("the list: version history with dates, each link's last delivered version and last use",
          [v["n"] for v in row["versions"]] == [1, 2] and all(v["added_at"] for v in row["versions"])
          and lk[gf]["last_version"] == 2 and lk[gp]["last_version"] == 1 and lk[gp]["version_n"] == 1
          and lk[gf]["version"] is None and lk[gf]["last_used"] and lk[gf]["downloads"] == 1 and lk[gf]["views"] == 1)
    check("the list holds no token hash, proof, gwrap, K2 or verifier",
          not any(k in json.dumps(row) for k in ('"th"', '"proof"', '"gwrap"', '"k2"', '"verifier"')))
    check("a Download link never hands the file through the item route (only the counted /download)",
          c.get("/api/a/%s/item/%s" % (tf, v2), headers=sess_h(kf, jf)).status_code == 403)

    # ------------------------------------------------ limits: views, downloads (in parallel)
    _, g3, k3, t3 = new_link(c, mid, km, "Three downloads", max_downloads=3)
    j3 = open_(c, t3, k3).json()
    with cf.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda _: download(c, t3, k3, j3).status_code, range(8)))
    check("8 downloads AT ONCE on a 3-download link: exactly 3 get the file", sorted(codes) == [200] * 3 + [410] * 5, codes)
    check("its count is 3 and the 4th answer says no downloads left",
          grant(mid, g3)["downloads"] == 3 and download(c, t3, k3, j3).json().get("state") == "limit")
    _, g2v, k2v, t2v = new_link(c, mid, km, "Two views", max_views=2, mode="view")
    with cf.ThreadPoolExecutor(6) as ex:
        codes = list(ex.map(lambda _: open_(c, t2v, k2v).status_code, range(6)))
    check("6 opens AT ONCE on a 2-view link: exactly 2 start", sorted(codes) == [200, 200, 410, 410, 410, 410], codes)
    check("the used-up link: info 410, its row says limit after the view ends",
          c.get("/api/a/" + t2v).status_code == 410 and grant(mid, g2v)["views"] == 2)
    _, g1, k1_, t1 = new_link(c, mid, km, "One use", max_views=1, max_downloads=1)
    j1 = open_(c, t1, k1_).json()
    check("max 1 view + 1 download: open, download once, then no more of either",
          download(c, t1, k1_, j1).status_code == 200 and download(c, t1, k1_, j1).status_code == 410
          and open_(c, t1, k1_).status_code == 410)
    check("limit alerts: view limit and download limit lines",
          "reached its view limit (1)" in alerts() and "reached its download limit (1)" in alerts())

    # view-only: no download, protected viewer, file through the session once
    _, gv, kv_, tv = new_link(c, mid, km, "Viewer", mode="view")
    jv = open_(c, tv, kv_).json()
    check("a view-only link: /download -> 403, the viewer page is the protected one (aview)",
          download(c, tv, kv_, jv).status_code == 403 and "aview.js" in c.get("/a/" + tv).text
          and "sview.js" in c.get("/a/" + tf).text)
    b = c.get("/api/a/%s/item/%s" % (tv, jv["items"][0]["id"]), headers=sess_h(kv_, jv))
    check("a view-only link's view gets the file once (then 410)", b.status_code == 200
          and decrypt(jv, kv_, b.content)[0] == V2
          and c.get("/api/a/%s/item/%s" % (tv, jv["items"][0]["id"]), headers=sess_h(kv_, jv)).status_code == 410)

    # stream ("in my container"): never through /open or /item
    rs = new_link(c, mid, km, "Stream", mode="stream")
    check("a stream link on a PDF item -> made, but it opens nowhere outside the container",
          rs[0].status_code == 201 and open_(c, rs[3], rs[2]).json().get("state") == "stream-only")
    check("a stream link pinned to a PDF version -> 400", new_link(c, mid, km, "S", mode="stream", version=v1)[0].status_code == 400)

    # bad limit shapes
    for bad in ({"max_views": 0}, {"max_views": True}, {"max_downloads": 10001}, {"mode": "print"},
                {"mode": "view", "max_downloads": 2}, {"mode": "view", "zip_": True}, {"kind": "once"},
                {"version": new_id()}):
        check("bad link %s -> 400" % json.dumps(bad), new_link(c, mid, km, **bad)[0].status_code == 400)

    # end date or none
    _, gn, kn, tn = new_link(c, mid, km, "Forever", kind="open")
    check('a named-item link with NO end (kind "open") works', open_(c, tn, kn).status_code == 200
          and grant(mid, gn)["until"] is None)
    _, ge, ke, te = new_link(c, mid, km, "Ends")
    with album._alock:
        a = rec(mid)
        album._grant(a, ge)["until"] = int(time.time()) - 1
        album.write_album(a)
    check("a link past its end date -> 410", open_(c, te, ke).status_code == 410)

    # zip flag reaches the viewer
    _, gz, kz, tz = new_link(c, mid, km, "Zipper", zip_=True)
    check("zip: the viewer is told to pack the download", c.get("/api/a/" + tz).json().get("zip") is True)

    # ------------------------------------------------ revoke
    _, gr, kr, trk = new_link(c, mid, km, "Revoked")
    jr = open_(c, trk, kr).json()
    rv = c.post("/api/managed/%s/grants/%s/revoke" % (mid, gr), json={}, headers=ADMIN_H)
    check("revoke -> 200; the link opens nothing and downloads nothing, even mid-view",
          rv.status_code == 200 and open_(c, trk, kr).status_code == 410 and download(c, trk, kr, jr).status_code == 410)
    check("revoke alert line", "link for Revoked was revoked" in alerts())
    check("other links still work after a revoke", open_(c, tf, kf).status_code == 200)

    # ------------------------------------------------ PIN
    _, gpin, kpin, tpin = new_link(c, mid, km, "Pin", pin="246810")
    rpin = open_(c, tpin, kpin, pin="246810")
    check("PIN link: right PIN opens and K2 comes back", rpin.status_code == 200 and rpin.json()["k2"])
    check("PIN link: wrong PIN -> 403 bad-pin", open_(c, tpin, kpin, pin="111111").json().get("state") == "bad-pin")

    # ------------------------------------------------ Guest links
    now = int(time.time())
    check("guest without an end date -> 400", new_link(c, mid, km, "G", kind="open", guest=True)[0].status_code == 400)
    check("guest longer than 31 days -> 400", new_link(c, mid, km, "G", guest=True, until=now + 40 * DAY)[0].status_code == 400)
    check("guest with a malformed end date -> 400 (not 500)",
          new_link(c, mid, km, "G", guest=True, until="soon")[0].status_code == 400)
    check("guest with 51 uses -> 400", new_link(c, mid, km, "G", guest=True, max_views=51)[0].status_code == 400)
    rg, gg, kg, tg = new_link(c, mid, km, "Visitor", mode="download", guest=True, max_views=2, max_downloads=1,
                              until=now + 3 * DAY)
    check("guest link: made, the viewer and list say Guest", rg.status_code == 201
          and c.get("/api/a/" + tg).json().get("guest") is True
          and next(x for x in c.get("/api/managed/list", headers=ADMIN_H).json()["items"] if x["id"] == mid)["links"][0]["guest"])
    jg = open_(c, tg, kg).json()
    check("guest download hits its limit (1, then 410 limit)", download(c, tg, kg, jg).status_code == 200
          and download(c, tg, kg, jg).json().get("state") == "limit")
    check("guest view limit: 2nd open works, 3rd -> 410", open_(c, tg, kg).status_code == 200 and open_(c, tg, kg).status_code == 410)
    check("guest alert lines are labelled guest", any("named item guide guest " in x and "link for Visitor " in x for x in alerts().splitlines()))
    abyss.GUEST_IP_LIMIT = 3
    abyss._ip_hits.clear()
    _, _, kg2, tg2 = new_link(c, mid, km, "Visitor2", guest=True, until=now + DAY)
    codes = [c.get("/api/a/" + tg2).status_code for _ in range(5)]
    check("guest links: stricter per-address limit (3 here, then 429); normal links unaffected",
          codes[:3] == [200] * 3 and codes[3:] == [429, 429] and all(c.get("/api/a/" + tf).status_code == 200 for _ in range(5)), codes)
    abyss.GUEST_IP_LIMIT = 100000

    # ------------------------------------------------ loans: returns on the date, version returned (swept)
    check("loan longer than 31 days -> 400", new_link(c, mid, km, "L", loan=True, until=now + 32 * DAY)[0].status_code == 400)
    r3, v3 = add_version(c, mid, km, V3, "guide-v3.pdf")
    _, gl, kl, tl = new_link(c, mid, km, "Borrower", mode="view", version=v2, loan=True, until=now + 14 * DAY)
    inf = c.get("/api/a/" + tl).json()
    check("loan: the viewer is told it is a loan and when it returns", inf.get("loan") is True and inf.get("until") == now + 14 * DAY)
    check("loan: opened many times during the loan", all(open_(c, tl, kl).status_code == 200 for _ in range(4)))
    # end every link that pins v1 or v2 except the loan, then end the loan
    with album._alock:
        a = rec(mid)
        for g in a["grants"]:
            if g.get("version") in (v1, v2) and g["id"] != gl:
                g["revoked_at"] = int(time.time())
            g["session"] = None
        album.write_album(a)
    album.sweep()
    check("v1 (lent pinned, no live link) is returned: ciphertext gone, row kept with swept_at",
          not os.path.exists(album._ipath(mid, v1)) and album._item(rec(mid), v1).get("swept_at"))
    check("v2 still lent: kept", os.path.exists(album._ipath(mid, v2)))
    with album._alock:
        a = rec(mid)
        album._grant(a, gl)["until"] = int(time.time()) - 1
        album.write_album(a)
    album.sweep()
    check("loan over: access ends (410) and v2 is returned (swept)", open_(c, tl, kl).status_code == 410
          and not os.path.exists(album._ipath(mid, v2)))
    check("the newest version (v3) is never swept; follow links still get it",
          os.path.exists(album._ipath(mid, v3)) and open_(c, tf, kf).json()["version"] == 3)

    # ------------------------------------------------ part seconds (Jason 11-24): longer choices, 0 = until lifted
    for v, code in ((30, 200), (60, 200), (120, 200), (300, 200), (0, 200), (7, 400)):
        check("settings part_seconds %s -> %d" % (v, code),
              c.post("/api/managed/%s/settings" % mid, json={"part_seconds": v}, headers=ADMIN_H).status_code == code)
    check("part_seconds 0 with hold off -> 400",
          c.post("/api/managed/%s/settings" % mid, json={"hold": False}, headers=ADMIN_H).status_code == 400)

    # ------------------------------------------------ privacy of the store and the alerts
    store = store_bytes()
    check("the store holds no plaintext and no file name",
          all(x not in store for x in (b"VERSION-ONE-PLAINTEXT", b"VERSION-TWO-PLAINTEXT", b"VERSION-THREE", b"guide-v1.pdf")))
    al = alerts()
    check("alert lines hold no token, PIN or email", tf not in al and "246810" not in al and "@" not in al)

    # ------------------------------------------------ delete
    check("delete the named item -> 200, every link 410, folder gone",
          c.delete("/api/managed/" + mid, headers=ADMIN_H).status_code == 200 and open_(c, tf, kf).status_code == 410
          and not os.path.exists(album._adir(mid)))

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
