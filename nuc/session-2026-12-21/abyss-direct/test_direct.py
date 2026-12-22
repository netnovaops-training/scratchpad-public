"""test_direct.py - checks for abyss-direct (direct.py), 2026-12-21. Run: python test_direct.py (in the test image).

Covers: admin-only upload, the 512 MB style cap (scaled down here: 4 MB cap, 1 MB pieces), offset / size / hash
refusals (a refused piece never moves the offset), one take only, wrong proof keeps the send, expiry + idle sweep,
another admin cannot see a send, the public rate limit, and NOTHING OPENED ON DISK during a whole send + take
(builtins.open / os.open patched to fail). Exits 1 on the first failure.
"""
import builtins
import hashlib
import os
import secrets
import sys

os.environ.update(DIRECT_CAP_MB="4", DIRECT_USER_MB="3", DIRECT_PIECE_MB="1", ABYSS_ADMIN_EMAILS="a@x.test,b@x.test",
                  ABYSS_PROXY_SECRET="s3cret-test", DIRECT_SWEEP_S="3600",
                  ABYSS_PUBLIC_URL="https://abyss.example.test")
from fastapi.testclient import TestClient  # noqa: E402

import direct  # noqa: E402

MB = 1048576
c = TestClient(direct.app, headers={"Origin": "https://abyss.example.test"})   # browsers send Origin
A = {"x-abyss-proxy": "s3cret-test", "x-auth-email": "a@x.test"}
B = {"x-abyss-proxy": "s3cret-test", "x-auth-email": "b@x.test"}
PUB = {"x-abyss-proxy": "s3cret-test"}
fails = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def new_send(total, hdr=A):
    h = secrets.token_bytes(32)
    r = c.post("/api/dsend/start", json={"total": total, "proof_sha": hashlib.sha256(h).hexdigest()}, headers=hdr)
    return r, h


def upload(sid, data):
    off = 0
    while off < len(data):
        piece = data[off:off + MB]
        r = c.put("/api/dsend/%s?offset=%d" % (sid, off), content=piece,
                  headers={**A, "x-piece-sha256": hashlib.sha256(piece).hexdigest()})
        assert r.status_code == 200, r.text
        off = r.json()["offset"]
    return c.post("/api/dsend/%s/finish" % sid, headers=A)


def reset():
    for sid in list(direct.SENDS):
        direct.drop(sid)
    direct._hits.clear()


# 1 auth
r, _ = new_send(10, hdr={"x-auth-email": "a@x.test"})
check("start without the proxy secret -> 403", r.status_code == 403)
r, _ = new_send(10, hdr={**PUB, "x-auth-email": "evil@x.test"})
check("start as a non-admin -> 403", r.status_code == 403)

# 2 full round trip, nothing opened on disk
reset()
data = secrets.token_bytes(2 * MB + 12345)
real_open, real_osopen = builtins.open, os.open
opened = []
builtins.open = lambda *a, **k: (opened.append(a[0]), real_open(*a, **k))[1]
os.open = lambda *a, **k: (opened.append(a[0]), real_osopen(*a, **k))[1]
try:
    r, h = new_send(len(data))
    sid = r.json()["id"]
    fin = upload(sid, data)
    peek = c.get("/api/d/%s" % sid, headers=PUB)
    bad = c.post("/api/d/%s/take" % sid, json={"proof": secrets.token_hex(32)}, headers=PUB)
    kept = sid in direct.SENDS
    good = c.post("/api/d/%s/take" % sid, json={"proof": h.hex()}, headers=PUB)
    again = c.post("/api/d/%s/take" % sid, json={"proof": h.hex()}, headers=PUB)
finally:
    builtins.open, os.open = real_open, real_osopen
check("start -> 201", r.status_code == 201)
check("finish -> path /d/<id>", fin.status_code == 200 and fin.json()["path"] == "/d/" + sid)
check("peek ready -> size", peek.status_code == 200 and peek.json()["size"] == len(data))
check("wrong proof -> 403 and the send is kept", bad.status_code == 403 and kept)
check("right proof -> the exact bytes", good.status_code == 200 and good.content == data)
check("second take -> 410", again.status_code == 410)
check("after take: nothing live, nothing reserved", not direct.SENDS and direct.reserved() == 0)
check("no file opened during send + take", opened == [])
check("no-store + CSP headers", good.headers.get("cache-control") == "no-store" and
      "default-src 'self'" in good.headers.get("content-security-policy", ""))

# 3 caps: 3 MB per account, 4 MB in all
reset()
r1, _ = new_send(3 * MB)
r2, _ = new_send(1 * MB)
r3, _ = new_send(1 * MB, hdr=B)
r4, _ = new_send(1 * MB, hdr=B)
r5, _ = new_send(3 * MB + 1, hdr=B)
check("3 MB fits one account", r1.status_code == 201)
check("1 more MB for the same account -> 507 (per account)", r2.status_code == 507 and "at a time" in r2.json()["error"])
check("another account still fits (4 MB in all)", r3.status_code == 201)
check("past 4 MB in all -> 507 full", r4.status_code == 507 and "full" in r4.json()["error"])
check("over the per-account cap alone -> 413", r5.status_code == 413)
check("list shows only my reserved bytes and my cap", c.get("/api/dsend", headers=A).json()["reserved"] == 3 * MB
      and c.get("/api/dsend", headers=A).json()["cap"] == 3 * MB)

# 4 piece refusals keep the offset
reset()
r, _ = new_send(2 * MB)
sid = r.json()["id"]
w = c.put("/api/dsend/%s?offset=5" % sid, content=b"x" * 10, headers=A)
check("wrong offset -> 409 with the real offset", w.status_code == 409 and w.json()["offset"] == 0)
big = c.put("/api/dsend/%s?offset=0" % sid, content=b"x" * (MB + 1), headers=A)
check("piece over PIECE -> 413, offset 0", big.status_code == 413 and c.get("/api/dsend/" + sid, headers=A).json()["offset"] == 0)
dmg = c.put("/api/dsend/%s?offset=0" % sid, content=b"y" * 100, headers={**A, "x-piece-sha256": "0" * 64})
check("damaged piece -> 422, offset 0", dmg.status_code == 422 and c.get("/api/dsend/" + sid, headers=A).json()["offset"] == 0)
early = c.post("/api/dsend/%s/finish" % sid, headers=A)
check("finish before all pieces -> 409", early.status_code == 409)
check("not ready -> public peek 410", c.get("/api/d/%s" % sid, headers=PUB).status_code == 410)
check("another admin -> 404", c.get("/api/dsend/" + sid, headers=B).status_code == 404)
check("another admin cannot cancel", c.post("/api/dsend/%s/cancel" % sid, headers=B).status_code == 404)
lst = c.get("/api/dsend", headers=A).json()
check("list shows my send", [i["id"] for i in lst["items"]] == [sid])
check("cancel -> gone", c.post("/api/dsend/%s/cancel" % sid, headers=A).status_code == 200 and not direct.SENDS)

# 5 sweep
reset()
r, _ = new_send(100)
s = direct.SENDS[r.json()["id"]]
check("young send survives a sweep", direct.sweep(s.created + 10) == 0)
check("idle unfinished send swept after IDLE", direct.sweep(s.touched + direct.IDLE) == 1 and not direct.SENDS)
r, h = new_send(100)
sid = r.json()["id"]
upload(sid, b"z" * 100)
s = direct.SENDS[sid]
check("ready send survives IDLE", direct.sweep(s.created + direct.IDLE + 1) == 0)
check("ready send swept at TTL", direct.sweep(s.created + direct.TTL) == 1 and not direct.SENDS)
check("wiped buffer is empty", len(s.buf) == 0)

# 6 public rate limit
reset()
codes = [c.get("/api/d/%s" % ("A" * 22), headers={**PUB, "cf-connecting-ip": "203.0.113.9"}).status_code
         for _ in range(direct.RATE_MIN + 1)]
check("rate limit: 30 x 410 then 429", codes[:-1] == [410] * direct.RATE_MIN and codes[-1] == 429)
other = c.get("/api/d/%s" % ("A" * 22), headers={**PUB, "cf-connecting-ip": "203.0.113.10"}).status_code
check("another address is not limited", other == 410)

# 7 another site
x = TestClient(direct.app, headers={"Origin": "https://evil.example"})
check("start from another site -> 403", x.post("/api/dsend/start", json={"total": 1, "proof_sha": "0" * 64}, headers=A).status_code == 403)
check("take from another site -> 403", x.post("/api/d/%s/take" % ("A" * 22), json={"proof": "0" * 64}, headers=PUB).status_code == 403)
check("GET without Origin still works", TestClient(direct.app).get("/api/d/%s" % ("C" * 22), headers={**PUB, "cf-connecting-ip": "198.51.100.1"}).status_code == 410)

# 8 page + static
check("page is served for any id", c.get("/d/" + "B" * 22).status_code == 200)
check("unknown static -> 404", c.get("/d/static/direct.py").status_code == 404)

print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
