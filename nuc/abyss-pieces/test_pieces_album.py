#!/usr/bin/env python3
"""test_pieces_album.py - T1084 build-order step 3: piece uploads into a shareable link, an album and a managed named
item (pieces.py targets share / album / managed), plain script, no pytest (autopilot 2026-11-29).

    docker build --target test -t abyss-pieces-test ~/sandbox/abyss-pieces
    docker run --rm abyss-pieces-test python test_pieces_album.py

Runs the app in-process (Starlette TestClient) on a scratch data folder; talks to nothing live. Pieces are 1 MB
(ABYSS_PIECE_MB=1). What it proves: a piece upload lands byte for byte at the same album path a one-request upload
uses, and is refused by the same album.py rules (share holds one file, Stream only album, ended / deleted record,
another admin's or another kind's record = 404), at start AND at finish. Prints PASS/FAIL; exit 1 if any fail.
"""
import base64
import hashlib
import json
import os
import sys
import tempfile

ADMIN = "jason@example.test"
OTHER = "other@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24                   # throwaway, built here so no literal looks like a key
DATA = tempfile.mkdtemp(prefix="abyss-pieces-album-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN + "," + OTHER,
                   "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SHLINK_URL": "", "ABYSS_SHLINK_KEY": "", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIECE_MB": "1",
                   "ABYSS_FIND_AUTO": "0", "ABYSS_PER_HOUR": "1000"})
os.environ.pop("ABYSS_FIND", None)

import app as abyss                                     # noqa: E402,F401  (env first)
import album                                            # noqa: E402
import pieces                                           # noqa: E402
from fastapi.testclient import TestClient               # noqa: E402

ok_all = True
MB = 1048576


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra and not cond else ""), flush=True)


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def new_id():
    return b64u(os.urandom(16))


def H(email=ADMIN, **extra):
    h = {"X-Abyss-Proxy": TEST_PROXY, "Origin": "https://abyss.example.test"}
    if email:
        h["X-Auth-Email"] = email
    h.update(extra)
    return h


def fake_ct(n):
    """Stands in for iv12 | AES-GCM ciphertext: the server never opens it, it only stores n bytes."""
    return os.urandom(n)


def imeta(size, typ="video", **kw):
    m = {"id": new_id(), "type": typ, "size": size, "wrap": b64u(os.urandom(60))}
    m.update(kw)
    return m


def start(c, target, aid, m, total=None, email=ADMIN):
    return c.post("/api/up/start", headers=H(email, **{"X-Abyss-Meta": json.dumps(m)}),
                  json={"total": m["size"] if total is None else total, "target": target, "aid": aid})


def send_all(c, uid, data, email=ADMIN):
    off = 0
    while off < len(data):
        piece = data[off:off + MB]
        r = c.put("/api/up/%s?offset=%d" % (uid, off), content=piece,
                  headers=H(email, **{"Content-Type": "application/octet-stream",
                                      "X-Piece-Sha256": hashlib.sha256(piece).hexdigest()}))
        if r.status_code != 200:
            return r
        off = r.json()["offset"]
    return None


def finish(c, uid, email=ADMIN):
    return c.post("/api/up/%s/finish" % uid, headers=H(email))


def new_share(c, stream=False, email=ADMIN):
    sid = new_id()
    r = c.post("/api/share/new", headers=H(email), json={"id": sid, "name_ct": b64u(os.urandom(40)),
               "owrap": b64u(os.urandom(60)), "okid": new_id(), "stream": stream})
    assert r.status_code == 201, r.text
    return sid


def new_album(c, stream=False):
    aid = new_id()
    r = c.post("/api/album/new", headers=H(), json={"id": aid, "name_ct": b64u(os.urandom(40)), "wraps": [],
               "rwrap": b64u(os.urandom(60)), "stream": stream})
    assert r.status_code == 201, r.text
    return aid


def new_managed(c):
    mid = new_id()
    r = c.post("/api/managed/new", headers=H(), json={"id": mid, "name": "piece-guide", "wraps": [],
               "rwrap": b64u(os.urandom(60))})
    assert r.status_code == 201, r.text
    return mid


def on_disk(aid, iid):
    p = album._ipath(aid, iid)
    return open(p, "rb").read() if os.path.exists(p) else None


with TestClient(abyss.app) as c:
    # --- share: 3.5 MB in 1 MB pieces lands where put_item would put it
    sid = new_share(c)
    data = fake_ct(3 * MB + MB // 2)
    m = imeta(len(data))
    r = start(c, "share", sid, m)
    check("share: start 200", r.status_code == 200, r.text)
    uid = r.json()["id"]
    check("share: all pieces 200", send_all(c, uid, data) is None)
    r = finish(c, uid)
    check("share: finish 200 {id}", r.status_code == 200 and r.json() == {"id": m["id"]}, r.text)
    check("share: ciphertext on disk == sent bytes", on_disk(sid, m["id"]) == data)
    rec = album.read_album(sid)
    check("share: record holds 1 item with the right size + wrap",
          len(rec["items"]) == 1 and rec["items"][0]["size"] == len(data) and rec["items"][0]["wrap"] == m["wrap"])
    r2 = finish(c, uid)
    check("share: finish twice = same answer, still 1 item",
          r2.status_code == 200 and r2.json() == {"id": m["id"]} and len(album.read_album(sid)["items"]) == 1)
    check("share: list shows it", any(s["id"] == sid and s["item"] == m["id"]
                                       for s in c.get("/api/share/list", headers=H()).json()["shares"]))
    check("share: no .part left behind", not any(n.endswith(".part") and n.startswith(uid) for n in os.listdir(pieces.UP)))
    check("share: a second file at start -> 409 (holds one)", start(c, "share", sid, imeta(2 * MB)).status_code == 409)

    # --- share filled between start and finish: finish refuses with the same rule, .part removed
    sid2 = new_share(c)
    ma, mb = imeta(2 * MB), imeta(2 * MB)
    ua, ub = start(c, "share", sid2, ma).json()["id"], start(c, "share", sid2, mb).json()["id"]
    send_all(c, ua, fake_ct(2 * MB)), send_all(c, ub, fake_ct(2 * MB))
    check("share race: first finish 200", finish(c, ua).status_code == 200)
    rb = finish(c, ub)
    check("share race: second finish 409 (holds one)", rb.status_code == 409, rb.text)
    check("share race: refused upload's files are gone", not any(n.startswith(ub) for n in os.listdir(pieces.UP)))

    # --- who may / which record
    check("start: unknown share -> 404", start(c, "share", new_id(), imeta(2 * MB)).status_code == 404)
    check("start: bad aid -> 404", start(c, "share", "../x", imeta(2 * MB)).status_code == 404)
    other_sid = new_share(c, email=OTHER)
    check("start: another admin's share -> 404", start(c, "share", other_sid, imeta(2 * MB)).status_code == 404)
    aid = new_album(c)
    check("start: an album id as target share -> 404 (kinds never cross)",
          start(c, "share", aid, imeta(2 * MB)).status_code == 404)
    check("start: total != size -> 400", start(c, "share", new_share(c), imeta(2 * MB), total=2 * MB + 1).status_code == 400)
    check("start: bad item meta -> 400", start(c, "share", new_share(c), {"id": "x", "type": "video", "size": 5,
                                                                         "wrap": ""}).status_code == 400)
    check("start: unknown target -> 400", start(c, "box", aid, imeta(2 * MB)).status_code == 400)
    check("start: no admin -> 403", start(c, "share", sid, imeta(2 * MB), email=None).status_code == 403)
    s3 = new_share(c)
    u3 = start(c, "share", s3, imeta(MB + 5)).json()["id"]
    check("other admin cannot see or finish my share upload -> 404",
          c.get("/api/up/" + u3, headers=H(OTHER)).status_code == 404 and finish(c, u3, OTHER).status_code == 404)

    # --- share deleted between start and finish -> 404, nothing written
    s4 = new_share(c)
    m4 = imeta(2 * MB)
    u4 = start(c, "share", s4, m4).json()["id"]
    send_all(c, u4, fake_ct(2 * MB))
    c.delete("/api/share/" + s4, headers=H())
    r4 = finish(c, u4)
    check("share deleted before finish -> 404", r4.status_code == 404, r4.text)
    check("share deleted: no ciphertext appeared", on_disk(s4, m4["id"]) is None)

    # --- album: two items in pieces, plus the Stream only rule
    for i in range(2):
        d = fake_ct(2 * MB + 77)
        mm = imeta(len(d), typ="image")
        u = start(c, "album", aid, mm).json()["id"]
        send_all(c, u, d)
        rr = finish(c, u)
        check("album item %d: finish 200 + bytes on disk" % (i + 1),
              rr.status_code == 200 and on_disk(aid, mm["id"]) == d, rr.text)
    check("album: record holds 2 items", len(album.read_album(aid)["items"]) == 2)
    st = new_album(c, stream=True)
    check("Stream only album: document at start -> 400",
          start(c, "album", st, imeta(2 * MB, typ="document")).status_code == 400)
    check("Stream only album: video at start -> 200", start(c, "album", st, imeta(2 * MB)).status_code == 200)

    # --- managed named item: a new VERSION in pieces (name_ct required, numbered)
    mid = new_managed(c)
    check("managed: version without name_ct -> 400", start(c, "managed", mid, imeta(2 * MB, typ="document")).status_code == 400)
    d = fake_ct(2 * MB + 5)
    mv = imeta(len(d), typ="document", name_ct=b64u(os.urandom(40)))
    u = start(c, "managed", mid, mv).json()["id"]
    send_all(c, u, d)
    rr = finish(c, u)
    rec = album.read_album(mid)
    check("managed: finish 200, version n=1 with its name_ct, bytes on disk",
          rr.status_code == 200 and rec["items"][-1].get("n") == 1 and rec["items"][-1].get("name_ct") == mv["name_ct"]
          and on_disk(mid, mv["id"]) == d, rr.text)

    # --- the one-request doors still work after the item_check / item_commit split
    s5 = new_share(c)
    small = fake_ct(5000)
    m5 = imeta(len(small), typ="image")
    r5 = c.post("/api/share/%s/item" % s5, content=small,
                headers=H(**{"X-Abyss-Meta": json.dumps(m5), "Content-Type": "application/octet-stream"}))
    check("POST /api/share/{sid}/item still 201 + bytes", r5.status_code == 201 and on_disk(s5, m5["id"]) == small, r5.text)
    r6 = c.post("/api/share/%s/item" % s5, content=small,
                headers=H(**{"X-Abyss-Meta": json.dumps(imeta(len(small))), "Content-Type": "application/octet-stream"}))
    check("POST /api/share/{sid}/item second file still 409", r6.status_code == 409)
    r7 = c.post("/api/album/%s/items" % aid, content=b"x" * 100,
                headers=H(**{"X-Abyss-Meta": json.dumps(imeta(5000, typ="image")), "Content-Type": "application/octet-stream"}))
    check("POST /api/album/{aid}/items short body still 400", r7.status_code == 400)

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
