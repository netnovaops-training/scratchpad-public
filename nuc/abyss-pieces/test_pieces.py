#!/usr/bin/env python3
"""test_pieces.py - T1084 uploads in pieces (pieces.py), plain script, no pytest (autopilot 2026-11-29).

    docker build --target test -t abyss-pieces-test ~/sandbox/abyss-pieces
    docker run --rm abyss-pieces-test python test_pieces.py

Runs the app in-process (Starlette TestClient) on a scratch data folder; talks to nothing live (Shlink unset, so
links come back long). Pieces are 1 MB here (ABYSS_PIECE_MB=1) so the many-piece checks are quick; the big check
puts PIECE back to 32 MB and sends 190 MB. Prints PASS/FAIL per check; exit 1 if any fail.
"""
import asyncio
import hashlib
import json
import os
import sys
import tempfile
import time

ADMIN = "jason@example.test"
OTHER = "other@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24                   # throwaway, built here so no literal looks like a key
DATA = tempfile.mkdtemp(prefix="abyss-pieces-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN + "," + OTHER,
                   "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SHLINK_URL": "", "ABYSS_SHLINK_KEY": "", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_PIECE_MB": "1",
                   "ABYSS_FIND_AUTO": "0", "ABYSS_PER_HOUR": "1000"})

import app as abyss                                     # noqa: E402
import pieces                                           # noqa: E402
from fastapi.testclient import TestClient               # noqa: E402
from starlette.requests import ClientDisconnect         # noqa: E402

ok_all = True
MB = 1048576


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra and not cond else ""), flush=True)


def meta(**kw):
    m = {"type": "video", "expiry_hours": 1, "view_seconds": "full", "recipient": "Piece test", "proof": "ab" * 32}
    m.update(kw)
    return json.dumps(m)


def H(email=ADMIN, **extra):
    h = {"X-Abyss-Proxy": TEST_PROXY, "Origin": "https://abyss.example.test"}
    if email:
        h["X-Auth-Email"] = email
    h.update(extra)
    return h


def start(c, total, email=ADMIN, **kw):
    return c.post("/api/up/start", headers=H(email, **{"X-Abyss-Meta": meta(**kw)}), json={"total": total})


def put(c, uid, offset, data, email=ADMIN, sha=None):
    h = H(email, **{"Content-Type": "application/octet-stream"})
    if sha:
        h["X-Piece-Sha256"] = sha
    return c.put("/api/up/%s?offset=%d" % (uid, offset), headers=h, content=data)


def up_files():
    return sorted(os.listdir(pieces.UP)) if os.path.isdir(pieces.UP) else []


with TestClient(abyss.app) as c:
    # --- who may
    check("start without admin -> 403 (gate)", start(c, 100, email=None).status_code == 403)
    r0 = c.post("/api/up/start", headers={"X-Auth-Email": ADMIN, "Origin": "https://abyss.example.test",
                                          "X-Abyss-Meta": meta()}, json={"total": 100})
    check("start with X-Auth-Email but no proxy secret -> 403", r0.status_code == 403)
    check("start with a cross-site Origin -> 403",
          c.post("/api/up/start", headers=H(Origin="https://evil.example"), json={"total": 100}).status_code == 403)
    # --- start checks
    check("start: bad meta -> 400", c.post("/api/up/start", headers=H(**{"X-Abyss-Meta": "{}"}),
                                           json={"total": 100}).status_code == 400)
    check("start: total too small -> 400", start(c, 10).status_code == 400)
    check("start: total over the limit -> 413", start(c, abyss.MAX_BYTES + 29).status_code == 413)
    check("start: target share refused for now -> 400",
          c.post("/api/up/start", headers=H(**{"X-Abyss-Meta": meta()}),
                 json={"total": 100, "target": "share:x"}).status_code == 400)

    # --- the plain flow: 2.5 MB in 1 MB pieces
    body = os.urandom(int(2.5 * MB))
    sent_before = len(abyss._sent.get(ADMIN, []))
    r = start(c, len(body))
    check("start -> 200 with id, offset 0, piece 1 MB", r.status_code == 200 and r.json()["offset"] == 0
          and r.json()["piece"] == MB, r.text)
    uid = r.json()["id"]
    check("session json is mode 600", oct(os.stat(os.path.join(pieces.UP, uid + ".json")).st_mode & 0o777) == "0o600")
    r = put(c, uid, 0, body[:MB])
    check("piece 1 -> offset 1 MB", r.status_code == 200 and r.json()["offset"] == MB, r.text)
    r = put(c, uid, 0, body[:MB])
    check("piece 1 again (replay) -> 409 with the real offset",
          r.status_code == 409 and r.json().get("offset") == MB, r.text)
    r = put(c, uid, MB, body[MB:2 * MB], sha="00" * 32)
    check("bad X-Piece-Sha256 -> 422, offset unchanged",
          r.status_code == 422 and r.json().get("offset") == MB, r.text)
    check("bad piece left nothing in the .part", os.path.getsize(os.path.join(pieces.UP, uid + ".part")) == MB)
    r = put(c, uid, MB, os.urandom(MB + 1))
    check("piece over PIECE -> 413, offset unchanged", r.status_code == 413 and r.json().get("offset") == MB, r.text)
    check("413 piece left nothing in the .part", os.path.getsize(os.path.join(pieces.UP, uid + ".part")) == MB)
    check("another admin: GET -> 404", c.get("/api/up/" + uid, headers=H(OTHER)).status_code == 404)
    check("another admin: PUT -> 404", put(c, uid, MB, body[MB:2 * MB], email=OTHER).status_code == 404)
    check("another admin: finish -> 404",
          c.post("/api/up/%s/finish" % uid, headers=H(OTHER)).status_code == 404)
    r = c.post("/api/up/%s/finish" % uid, headers=H())
    check("finish before all pieces -> 409 with offset", r.status_code == 409 and r.json().get("offset") == MB)
    r = c.get("/api/up/" + uid, headers=H())
    check("GET status -> offset 1 MB of 2.5 MB", r.json() == {"offset": MB, "total": len(body), "done": False}, r.text)
    # resume the way send.js will after a drop: ask GET for the offset, carry on from there
    off = c.get("/api/up/" + uid, headers=H()).json()["offset"]
    while off < len(body):
        rr = put(c, uid, off, body[off:off + MB])
        off = rr.json()["offset"]
    check("PUT past the total -> 413", put(c, uid, len(body), b"x").status_code == 413)
    r = c.post("/api/up/%s/finish" % uid, headers=H())
    check("finish -> 200 with id + link", r.status_code == 200 and "id" in r.json() and "/v/" in r.json()["link"],
          r.text)
    oid = r.json()["id"]
    with open(os.path.join(DATA, oid, "blob"), "rb") as f:
        check("blob on disk == the sent bytes", f.read() == body)
    m = abyss.read_meta(oid)
    check("meta: size, one part, by", m["size"] == len(body) and m["parts"] == [{"type": "video", "size": len(body)}]
          and m["by"] == ADMIN)
    r2 = c.post("/api/up/%s/finish" % uid, headers=H())
    check("finish twice -> the same answer, no second item", r2.json() == r.json()
          and sum(1 for n in os.listdir(DATA) if abyss.ID_RE.match(n)) == 1)
    check("PUT after finish -> 409", put(c, uid, len(body), b"x").status_code == 409)
    check("hourly limit counted once for the whole upload", len(abyss._sent.get(ADMIN, [])) == sent_before + 1)
    info = c.get("/api/items/" + oid)
    check("the item opens like any item (GET /api/items/{id} 200)", info.status_code == 200, info.text)

    # --- a PIN item: the 64-byte head crosses a piece edge and never reaches the .part
    head = os.urandom(32) + os.urandom(32)
    ct = os.urandom(MB + 500)
    pbody = head + ct
    r = start(c, len(pbody), pin={"salt": "cd" * 16, "iter": abyss.PIN_ITER})
    puid = r.json()["id"]
    off = 0
    for n in (10, 100, MB):                                 # 10 bytes = inside the head; 100 = crosses it
        rr = put(c, puid, off, pbody[off:off + n])
        off = rr.json()["offset"]
    while off < len(pbody):
        off = put(c, puid, off, pbody[off:off + MB]).json()["offset"]
    check("PIN: .part holds only ciphertext", os.path.getsize(os.path.join(pieces.UP, puid + ".part")) == len(ct))
    r = c.post("/api/up/%s/finish" % puid, headers=H())
    check("PIN: finish -> 200", r.status_code == 200, r.text)
    pm = abyss.read_meta(r.json()["id"])
    import base64
    check("PIN: meta k2 + verifier from the head",
          pm["pin"]["k2"] == base64.urlsafe_b64encode(head[:32]).decode().rstrip("=")
          and pm["pin"]["verifier"] == head[32:].hex())
    with open(os.path.join(DATA, r.json()["id"], "blob"), "rb") as f:
        check("PIN: blob == ciphertext without the head", f.read() == ct)
    sess = json.load(open(os.path.join(pieces.UP, puid + ".json")))
    check("PIN: the head is wiped from the session after finish", sess["head"] == "")

    # --- an album whose body does not match its parts: refused at finish, files gone
    ab = os.urandom(3000)
    r = start(c, len(ab), parts=[{"type": "image", "size": 1000}, {"type": "image", "size": 1000}])
    auid = r.json()["id"]
    put(c, auid, 0, ab)
    items_before = set(os.listdir(DATA))
    r = c.post("/api/up/%s/finish" % auid, headers=H())
    check("parts mismatch -> 400 at finish", r.status_code == 400, r.text)
    check("parts mismatch: upload files and item folder removed",
          not any(n.startswith(auid) for n in up_files()) and set(os.listdir(DATA)) == items_before)

    # --- cancel
    cuid = start(c, 5000).json()["id"]
    put(c, cuid, 0, os.urandom(100))
    check("cancel -> ok, files gone", c.post("/api/up/%s/cancel" % cuid, headers=H()).json() == {"ok": True}
          and not any(n.startswith(cuid) for n in up_files()))
    check("cancel twice -> 404", c.post("/api/up/%s/cancel" % cuid, headers=H()).status_code == 404)

    # --- a dropped signal mid-piece: the half piece is undone (no TestClient way to drop, so call _put directly)
    duid = start(c, 3 * MB).json()["id"]
    put(c, duid, 0, os.urandom(MB))

    class _Drop:
        async def stream(self):
            yield os.urandom(300000)
            raise ClientDisconnect()
    s = pieces._load(duid, ADMIN)
    rr = asyncio.run(pieces._put(duid, s, _Drop(), ""))
    check("disconnect mid-piece -> 400", rr.status_code == 400, str(rr.status_code))
    check("disconnect mid-piece: .part back to 1 MB, offset 1 MB",
          os.path.getsize(os.path.join(pieces.UP, duid + ".part")) == MB
          and c.get("/api/up/" + duid, headers=H()).json()["offset"] == MB)

    # --- sweep: idle > 1 h goes, fresh stays, the item folders are not touched
    items = sorted(n for n in os.listdir(DATA) if abyss.ID_RE.match(n))
    old = time.time() - 7200
    for n in up_files():
        if n.startswith(duid):
            os.utime(os.path.join(pieces.UP, n), (old, old))
    fresh = start(c, 5000).json()["id"]
    out = pieces.sweep()
    check("sweep drops the idle upload", not any(n.startswith(duid) for n in up_files()) and out["parts"] >= 1)
    check("sweep keeps a fresh upload", any(n.startswith(fresh) for n in up_files()))
    check("sweep leaves the item folders alone",
          sorted(n for n in os.listdir(DATA) if abyss.ID_RE.match(n)) == items)
    check("app.sweep ignores the uploads folder", "uploads" in os.listdir(DATA)
          and abyss.sweep()["parts"] == 0 and os.path.isdir(pieces.UP))

    # --- the one-request door still works after the create() refactor
    small = os.urandom(5000)
    r = c.post("/api/items", headers=H(**{"X-Abyss-Meta": meta(), "Content-Type": "application/octet-stream"}),
               content=small)
    check("POST /api/items still 200 (refactor)", r.status_code == 200, r.text)
    check("POST /api/items empty -> 400 (shared check)",
          c.post("/api/items", headers=H(**{"X-Abyss-Meta": meta(), "Content-Type": "application/octet-stream"}),
                 content=b"x" * 10).status_code == 400)

    # --- big: 190 MB in real 32 MB pieces (the Cloudflare case: every request < 100 MB)
    pieces.PIECE = 32 * MB
    big = 190 * MB
    r = start(c, big)
    buid = r.json()["id"]
    h = hashlib.sha256()
    off, biggest = 0, 0
    t0 = time.time()
    while off < big:
        chunk = os.urandom(min(32 * MB, big - off))
        h.update(chunk)
        biggest = max(biggest, len(chunk))
        rr = put(c, buid, off, chunk, sha=hashlib.sha256(chunk).hexdigest())
        if rr.status_code != 200:
            break
        off = rr.json()["offset"]
    r = c.post("/api/up/%s/finish" % buid, headers=H())
    check("190 MB in 32 MB pieces -> finish 200", r.status_code == 200, r.text[:200])
    hb = hashlib.sha256()
    with open(os.path.join(DATA, r.json()["id"], "blob"), "rb") as f:
        for blk in iter(lambda: f.read(4 * MB), b""):
            hb.update(blk)
    check("190 MB: blob sha256 == sent sha256", hb.hexdigest() == h.hexdigest())
    check("190 MB: no request body was over 100 MB", biggest < 100 * 1000 * 1000)
    print("190 MB took %.1f s in-process" % (time.time() - t0), flush=True)

print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
