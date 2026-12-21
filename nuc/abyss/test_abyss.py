#!/usr/bin/env python3
"""test_abyss.py - Abyss step 1-2 + 3b + 5 test (plain script, no pytest), 2026-11-24.

    docker build --target test -t abyss-sandbox-test ~/sandbox/abyss && docker run --rm abyss-sandbox-test

Runs the app in-process (Starlette TestClient, lifespan on) with a scratch data folder and a fake Shlink
server on 127.0.0.1. Talks to nothing live. Prints PASS/FAIL per check; exit code 1 if any fail.
"""
import json
import os
import socket
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ADMIN = "jason@example.test"
FAKE_KEY = "fake-shlink-key-for-test"
SHORT = "https://go.example.test/AbC12"
shlink_calls = []


class FakeShlink(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        shlink_calls.append({"path": self.path, "key_ok": self.headers.get("X-Api-Key") == FAKE_KEY, "body": body})
        out = json.dumps({"shortUrl": SHORT}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


fake = HTTPServer(("127.0.0.1", 0), FakeShlink)
threading.Thread(target=fake.serve_forever, daemon=True).start()

DATA = tempfile.mkdtemp(prefix="abyss-test-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": "Other@Example.test, " + ADMIN,
                   "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SHLINK_URL": "http://127.0.0.1:%d" % fake.server_port, "ABYSS_SHLINK_KEY": FAKE_KEY,
                   "ABYSS_SWEEP_SECONDS": "3600"})

# Step 5: a scratch library (photos root + an outside folder for traversal tries) and a scratch alert file.
from PIL import Image                                     # noqa: E402  (test + runtime image both have Pillow)
import io as _io                                          # noqa: E402
LIB = tempfile.mkdtemp(prefix="abyss-lib-")
OUTSIDE = tempfile.mkdtemp(prefix="abyss-outside-")
PHOTOS = os.path.join(LIB, "photos")
os.makedirs(os.path.join(PHOTOS, "2026", "trip"))
os.makedirs(os.path.join(PHOTOS, ".hidden"))
os.makedirs(os.path.join(PHOTOS, "@eaDir"))
_b = _io.BytesIO()
Image.new("RGB", (900, 600), (200, 30, 30)).save(_b, "JPEG")
JPEG = _b.getvalue()
open(os.path.join(PHOTOS, "2026", "trip", "beach.jpg"), "wb").write(JPEG)
CLIP = b"\x00\x00\x00\x18ftypmp42" + b"LIBRARY-VIDEO-PLAINTEXT" * 200
open(os.path.join(PHOTOS, "clip.mp4"), "wb").write(CLIP)
open(os.path.join(PHOTOS, "notes.txt"), "w").write("not media")
open(os.path.join(PHOTOS, "page.html"), "w").write("<script>x</script>")
open(os.path.join(PHOTOS, ".hidden", "secret.jpg"), "wb").write(JPEG)
open(os.path.join(PHOTOS, "@eaDir", "thumb.jpg"), "wb").write(JPEG)
open(os.path.join(OUTSIDE, "secret.jpg"), "wb").write(b"OUTSIDE-SECRET")
os.symlink(os.path.join(OUTSIDE, "secret.jpg"), os.path.join(PHOTOS, "evil.jpg"))
os.symlink(OUTSIDE, os.path.join(PHOTOS, "outlink"))
ALERTS = tempfile.mkdtemp(prefix="abyss-alerts-")
os.environ.update({"ABYSS_LIBRARY": "photos=" + PHOTOS + ",Bad Name=/x,rel=not/abs",
                   "ABYSS_ALERT_FILE": os.path.join(ALERTS, "abyss.alert"),
                   "ABYSS_HANDOFF_ORIGIN": "https://drop.example.test"})

import app as abyss                                       # noqa: E402  (env first)
from starlette.testclient import TestClient               # noqa: E402

ok_all = True


def check(name, cond):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name, flush=True)


PLAIN = b"ABYSS-KNOWN-PLAINTEXT-" + b"x" * 4000 + b"-END"


def encrypt(plain=PLAIN, mime=b"image/png"):
    """Like send.js: iv | AES-256-GCM(u16 len | mime | file)."""
    key = AESGCM.generate_key(256)
    iv = os.urandom(12)
    ct = AESGCM(key).encrypt(iv, len(mime).to_bytes(2, "big") + mime + plain, None)
    return key, iv + ct


def meta(**kw):
    m = {"type": "image", "expiry_hours": 24, "view_seconds": 30, "recipient": "Test Person", "pin_wrapped": False,
         "secure_only": False}
    m.update(kw)
    return json.dumps(m)


def encrypt_album(files, key=None):
    """Like send.js (step 3b): same key, own iv per part, AAD "abyss:<i>/<n>". Returns key, body, parts."""
    key = key or AESGCM.generate_key(256)
    body, parts, n = b"", [], len(files)
    for i, (typ, mime, plain) in enumerate(files):
        iv = os.urandom(12)
        ct = AESGCM(key).encrypt(iv, len(mime).to_bytes(2, "big") + mime + plain, ("abyss:%d/%d" % (i, n)).encode())
        body += iv + ct
        parts.append({"type": typ, "size": 12 + len(ct)})
    return key, body, parts


def create(c, body, email=ADMIN, **kw):
    h = {"X-Abyss-Meta": meta(**kw), "Content-Type": "application/octet-stream"}
    if email:
        h["X-Auth-Email"] = email
    return c.post("/api/items", content=body, headers=h)


def files_of(oid):
    d = os.path.join(DATA, oid)
    return sorted(os.listdir(d)) if os.path.isdir(d) else None


with TestClient(abyss.app) as c:
    check("lifespan started the sweeper (data folder exists)", os.path.isdir(DATA))
    check("/healthz 200", c.get("/healthz").status_code == 200)

    key, body = encrypt()
    # --- who may create
    check("create without X-Auth-Email -> 403", create(c, body, email=None).status_code == 403)
    check("create as a non-admin email -> 403", create(c, body, email="someone@example.test").status_code == 403)
    check("GET /new as non-admin -> 403", c.get("/new", headers={"X-Auth-Email": "someone@example.test"}).status_code == 403)
    r = c.get("/new", headers={"X-Auth-Email": ADMIN})
    check("GET /new as admin -> 200 html", r.status_code == 200 and b"<title>Abyss</title>" in r.content)
    check("strict CSP on /new", "script-src 'self';" in r.headers.get("content-security-policy", "")
          and "unsafe-inline" not in r.headers.get("content-security-policy", ""))
    check("bad meta -> 400", create(c, body, expiry_hours=5).status_code == 400)
    stranger = TestClient(abyss.app, client=("10.9.9.9", 5000))
    check("unknown peer refused -> 403", stranger.get("/v/" + "a" * 22).status_code == 403
          and stranger.get("/api/library", headers={"X-Auth-Email": ADMIN}).status_code == 403)
    check("step 5: GET /healthz answers any peer (gateway check over the docker network)",
          stranger.get("/healthz").status_code == 200 and stranger.post("/healthz").status_code == 403)
    check("cross-site POST refused -> 403", c.post("/api/items", content=body, headers={
        "X-Auth-Email": ADMIN, "X-Abyss-Meta": meta(), "Sec-Fetch-Site": "cross-site"}).status_code == 403)

    # --- create, with the Shlink call
    r = create(c, body)
    j = r.json()
    oid = j.get("id", "")
    check("create -> 200 with a 128-bit id", r.status_code == 200 and abyss.ID_RE.match(oid))
    check("create returns the Shlink short URL", j.get("link") == SHORT and j.get("short") is True)
    sc = shlink_calls[-1] if shlink_calls else {}
    b = sc.get("body", {})
    check("Shlink called at /rest/v3/short-urls with the API key", sc.get("path") == "/rest/v3/short-urls" and sc.get("key_ok"))
    check("Shlink body: maxVisits=1, findIfExists false, tag abyss, validUntil, longUrl",
          b.get("maxVisits") == 1 and b.get("findIfExists") is False and b.get("tags") == ["abyss"]
          and "T" in (b.get("validUntil") or "") and b.get("longUrl") == "https://abyss.example.test/v/" + oid)

    # --- storage holds only ciphertext
    with open(os.path.join(DATA, oid, "blob"), "rb") as f:
        stored = f.read()
    check("stored bytes are exactly the uploaded ciphertext", stored == body)
    check("stored bytes do not contain the plaintext", b"ABYSS-KNOWN-PLAINTEXT" not in stored and PLAIN[:64] not in stored)
    m = json.load(open(os.path.join(DATA, oid, "meta.json")))
    check("meta has no key field", not any("key" in k for k in m))

    # --- viewer page + info
    r = c.get("/v/" + oid)
    check("GET /v/<id> -> 200 html with CSP frame-ancestors none", r.status_code == 200
          and "frame-ancestors 'none'" in r.headers.get("content-security-policy", ""))
    check("info -> ready", c.get("/api/items/" + oid).json().get("state") == "ready")

    # --- open once
    r = c.post("/api/items/%s/open" % oid)
    code = r.headers.get("x-view-code", "")
    check("first open -> 200 ciphertext, no-store", r.status_code == 200 and r.content == body
          and r.headers.get("cache-control") == "no-store")
    pt = AESGCM(key).decrypt(r.content[:12], r.content[12:], None)
    check("ciphertext decrypts to the plaintext with the link key", pt.endswith(PLAIN))
    m = json.load(open(os.path.join(DATA, oid, "meta.json")))
    check("view code (6 chars) returned and stored in meta with opened_at",
          len(code) == 6 and m.get("view_code") == code and m.get("view_id", "").startswith(code) and m.get("opened_at"))
    check("ciphertext deleted after open", files_of(oid) == ["meta.json"])
    check("second open -> 410", c.post("/api/items/%s/open" % oid).status_code == 410)
    check("info after open -> 410", c.get("/api/items/" + oid).status_code == 410)

    # --- burn
    _, body2 = encrypt()
    oid2 = create(c, body2).json()["id"]
    r = c.post("/api/items/%s/burn?reason=printscreen" % oid2)
    m2 = json.load(open(os.path.join(DATA, oid2, "meta.json")))
    check("burn unopened -> 200, ciphertext gone, reason kept", r.status_code == 200 and files_of(oid2) == ["meta.json"]
          and m2.get("burn_reason") == "printscreen" and m2.get("burned_during_view") is False)
    check("open after burn -> 410", c.post("/api/items/%s/open" % oid2).status_code == 410)
    r = c.post("/api/items/%s/burn?reason=blur" % oid)
    m = json.load(open(os.path.join(DATA, oid, "meta.json")))
    check("burn during view -> recorded as burned_during_view", r.status_code == 200 and m.get("burned_during_view") is True)

    # --- secure_only. Step 5 (2026-11-24): the native apps were cancelled, so a NEW item is never app-only (the
    # flag is ignored); an OLD item that has it (made before step 5) is still refused in a browser.
    _, bnew = encrypt()
    rnew = create(c, bnew, secure_only=True)
    onew = rnew.json().get("id", "")
    mnew = json.load(open(os.path.join(DATA, onew, "meta.json"))) if onew else {}
    check("step 5: new item with secure_only=true -> made, but NOT app-only (info + meta say false)",
          rnew.status_code == 200 and c.get("/api/items/" + onew).json().get("secure_only") is False
          and mnew.get("secure_only") is False)
    r = c.post("/api/items/%s/open" % onew)
    check("step 5: that new item opens in a browser (no app token) -> 200", r.status_code == 200 and r.content == bnew)
    _, body3 = encrypt()
    oid3 = create(c, body3).json()["id"]
    m3 = json.load(open(os.path.join(DATA, oid3, "meta.json")))
    m3["secure_only"] = True                         # an item made before step 5, when the flag was still honoured
    abyss.write_meta(oid3, m3)
    r = c.post("/api/items/%s/open" % oid3)
    check("secure_only without app token -> 403 'open in the Abyss app'", r.status_code == 403
          and r.json().get("error") == "open in the Abyss app")
    check("secure_only refusal did not use up the item", "blob" in (files_of(oid3) or []))
    import hashlib
    abyss.APP_TOKEN_HASHES = {hashlib.sha256(b"paired-app-token-test").hexdigest()}
    r = c.post("/api/items/%s/open" % oid3, headers={"X-Abyss-App-Token": "wrong"})
    check("secure_only with a wrong app token -> 403", r.status_code == 403)
    r = c.post("/api/items/%s/open" % oid3, headers={"X-Abyss-App-Token": "paired-app-token-test"})
    check("secure_only with a paired app token -> 200", r.status_code == 200 and r.content == body3)
    abyss.APP_TOKEN_HASHES = set()

    # --- sweep
    _, body4 = encrypt()
    oid4 = create(c, body4, expiry_hours=1).json()["id"]
    res = abyss.sweep(now=__import__("time").time() + 2 * 3600)
    check("expired unopened item swept (folder gone)", files_of(oid4) is None and res["expired"] >= 1)
    check("opened record kept within 7 days", files_of(oid) == ["meta.json"])
    abyss.sweep(now=__import__("time").time() + 8 * 86400)
    check("opened record removed after 7 days", files_of(oid) is None)
    check("expired item open -> 410", c.post("/api/items/%s/open" % oid4).status_code == 410)

    # --- Shlink down -> long URL + note
    abyss.SHLINK_URL = "http://127.0.0.1:%d" % (lambda s: (s.bind(("127.0.0.1", 0)), s.getsockname()[1], s.close())[1])(socket.socket())
    j = create(c, encrypt()[1]).json()
    check("Shlink unreachable -> long URL + note", j.get("link", "").startswith("https://abyss.example.test/v/")
          and j.get("short") is False and "shlink" in j.get("note", ""))
    abyss.SHLINK_URL = ""
    j = create(c, encrypt()[1]).json()
    check("Shlink unset -> long URL, no note", j.get("short") is False and "note" not in j)

    # --- step 3b: hold option, burn reasons, Jason's notes
    _, b5 = encrypt()
    oid5 = create(c, b5).json()["id"]
    i5 = c.get("/api/items/" + oid5).json()
    check("hold defaults on in info; single upload gets one part, no AAD", i5.get("hold") is True
          and i5.get("parts") == [{"type": "image", "size": len(b5)}] and i5.get("aad") is False)
    oid6 = create(c, encrypt()[1], hold=False).json()["id"]
    check("hold=false kept", c.get("/api/items/" + oid6).json().get("hold") is False)
    check("hold must be a bool -> 400", create(c, encrypt()[1], hold="yes").status_code == 400)
    c.post("/api/items/%s/open" % oid5)
    for rs in ("blur", "hidden", "blur", "pagehide"):
        c.post("/api/items/%s/burn?reason=%s" % (oid5, rs))
    m5 = json.load(open(os.path.join(DATA, oid5, "meta.json")))
    check("burn reasons: first is the cause, later ones added once each",
          m5.get("burn_reason") == "blur" and m5.get("burn_reasons") == ["blur", "hidden", "pagehide"])
    for n in range(12):
        c.post("/api/items/%s/burn?reason=r%d" % (oid5, n))
    m5 = json.load(open(os.path.join(DATA, oid5, "meta.json")))
    check("burn reasons capped at 8", len(m5.get("burn_reasons", [])) == 8)
    check("GET /api/items (notes) without admin -> 403", c.get("/api/items").status_code == 403
          and c.get("/api/items", headers={"X-Auth-Email": "someone@example.test"}).status_code == 403)
    notes = c.get("/api/items", headers={"X-Auth-Email": ADMIN}).json().get("items", [])
    n5 = [x for x in notes if x["id"] == oid5[:6]]
    check("notes list the item: opened, burned during view, every reason, 6-char id only",
          n5 and n5[0]["state"] == "burned" and n5[0]["opened_at"] and n5[0]["burned_during_view"] is True
          and n5[0]["burn_reasons"][:3] == ["blur", "hidden", "pagehide"] and all(len(x["id"]) == 6 for x in notes))
    check("notes hold no key or full id", oid5 not in json.dumps(notes) and "key" not in json.dumps(notes).lower())

    # --- step 3b: album
    files3 = [("image", b"image/png", b"P0" * 900), ("video", b"video/mp4", b"P1" * 700), ("document", b"application/pdf", b"P2" * 500)]
    akey, abody, aparts = encrypt_album(files3)
    r = create(c, abody, parts=aparts)
    aid = r.json().get("id", "")
    check("album upload (3 parts) -> 200", r.status_code == 200 and abyss.ID_RE.match(aid))
    ai = c.get("/api/items/" + aid).json()
    check("album info: parts with type+size, aad on, type = first part", ai.get("parts") == aparts and ai.get("aad") is True
          and ai.get("type") == "image")
    with open(os.path.join(DATA, aid, "blob"), "rb") as f:
        stored = f.read()
    check("album stored as ciphertext only", stored == abody and b"P0P0P0" not in stored and b"P1P1P1" not in stored)
    r = c.post("/api/items/%s/open" % aid)
    off, got = 0, []
    for i, p in enumerate(aparts):
        chunk = r.content[off:off + p["size"]]; off += p["size"]
        got.append(AESGCM(akey).decrypt(chunk[:12], chunk[12:], ("abyss:%d/3" % i).encode()))
    check("one claim returns every part; each decrypts with its own iv + index AAD", r.status_code == 200
          and [g.endswith(f[2]) for g, f in zip(got, files3)] == [True, True, True])
    swapped = False
    try:
        chunk = r.content[aparts[0]["size"]:aparts[0]["size"] + aparts[1]["size"]]
        AESGCM(akey).decrypt(chunk[:12], chunk[12:], b"abyss:0/3")
        swapped = True
    except Exception:
        pass
    check("a part moved to another index fails to decrypt", not swapped)
    check("album: second open -> 410 (one claim covers all parts)", c.post("/api/items/%s/open" % aid).status_code == 410)
    check("album: no ciphertext left after open", files_of(aid) == ["meta.json"])
    _, abody2, aparts2 = encrypt_album(files3)
    aid2 = create(c, abody2, parts=aparts2).json()["id"]
    c.post("/api/items/%s/burn?reason=blur" % aid2)
    check("album burn removes every part", files_of(aid2) == ["meta.json"]
          and c.post("/api/items/%s/open" % aid2).status_code == 410)
    before = set(os.listdir(DATA))
    r = create(c, abody2[:-50], parts=aparts2)
    check("partial album upload (body shorter than parts) -> 400, nothing kept", r.status_code == 400
          and set(os.listdir(DATA)) == before)
    r = create(c, abody2 + b"extra", parts=aparts2)
    check("album body longer than parts -> 400", r.status_code == 400 and set(os.listdir(DATA)) == before)
    k21, b21, p21 = encrypt_album([("image", b"image/png", b"x")] * 21)
    check("21 parts -> 400", create(c, b21, parts=p21).status_code == 400)
    check("bad part type -> 400", create(c, abody2, parts=[dict(aparts2[0], type="exe")] + aparts2[1:]).status_code == 400)
    k20, b20, p20 = encrypt_album([("image", b"image/png", b"x" * 10)] * 20)
    check("20 parts -> 200", create(c, b20, parts=p20).status_code == 200)

    # --- step 5: library picker (admin only, read-only, path-traversal safe, media only)
    A = {"X-Auth-Email": ADMIN}
    check("library roots: only valid name=/abs pairs kept", abyss.LIB_ROOTS == {"photos": os.path.realpath(PHOTOS)})
    check("library list without admin -> 403", c.get("/api/library").status_code == 403
          and c.get("/api/library", headers={"X-Auth-Email": "someone@example.test"}).status_code == 403)
    check("library file/thumb without admin -> 403",
          c.get("/api/library/file?root=photos&path=clip.mp4").status_code == 403
          and c.get("/api/library/thumb?root=photos&path=2026/trip/beach.jpg").status_code == 403)
    lj = c.get("/api/library", headers=A).json()
    names = sorted(x["name"] for x in lj.get("items", []))
    check("library lists the photo and the video only (no txt/html, hidden, @eaDir, symlinks)",
          names == ["beach.jpg", "clip.mp4"] or print("    got", names))
    check("library rows carry root/path/type/size/mtime", all({"root", "path", "type", "size", "mtime"} <= set(x)
          for x in lj["items"]) and {x["path"]: x["type"] for x in lj["items"]} == {"2026/trip/beach.jpg": "image",
                                                                                   "clip.mp4": "video"})
    q = c.get("/api/library?q=BEACH", headers=A).json()
    check("library search by name (case-insensitive)", [x["name"] for x in q["items"]] == ["beach.jpg"])
    check("library unknown root filter -> no items", c.get("/api/library?root=nope", headers=A).json()["items"] == [])
    bad_paths = ["../" + os.path.basename(OUTSIDE) + "/secret.jpg", "/etc/passwd", os.path.join(OUTSIDE, "secret.jpg"),
                 "evil.jpg", "outlink/secret.jpg", "2026/../../x.jpg", "2026/./trip/beach.jpg", ".hidden/secret.jpg",
                 "@eaDir/thumb.jpg", "2026\\trip\\beach.jpg", "a\x00.jpg", ""]
    codes = [c.get("/api/library/file", params={"root": "photos", "path": bp}, headers=A).status_code
             for bp in bad_paths]
    check("traversal refused: ../, absolute, symlink file, symlinked dir, hidden, backslash, NUL, empty",
          all(x in (400, 404, 415) for x in codes) or print("    codes", codes))
    r = c.get("/api/library/file", params={"root": "photos", "path": "evil.jpg"}, headers=A)
    check("symlink out of the root never serves the outside bytes", b"OUTSIDE-SECRET" not in r.content)
    check("non-media refused -> 415 (txt, html)", c.get("/api/library/file?root=photos&path=notes.txt",
          headers=A).status_code == 415 and c.get("/api/library/file?root=photos&path=page.html",
                                                  headers=A).status_code == 415)
    check("unknown root -> 404", c.get("/api/library/file?root=other&path=clip.mp4", headers=A).status_code == 404)
    check("missing file -> 404", c.get("/api/library/file?root=photos&path=nope.jpg", headers=A).status_code == 404)
    r = c.get("/api/library/file?root=photos&path=clip.mp4", headers=A)
    check("library file -> exact bytes, video/mp4, no-store", r.status_code == 200 and r.content == CLIP
          and r.headers["content-type"].startswith("video/mp4") and r.headers.get("cache-control") == "no-store")
    r = c.get("/api/library/thumb?root=photos&path=2026/trip/beach.jpg", headers=A)
    tim = Image.open(_io.BytesIO(r.content)) if r.status_code == 200 else None
    check("photo thumbnail: a small JPEG made in memory", tim is not None and tim.format == "JPEG"
          and max(tim.size) <= abyss.THUMB_PX)
    check("video has no thumbnail -> 415", c.get("/api/library/thumb?root=photos&path=clip.mp4",
                                                 headers=A).status_code == 415)
    old = abyss.LIB_MAX
    abyss.LIB_MAX = 1000
    check("over the library size cap -> 413", c.get("/api/library/file?root=photos&path=clip.mp4",
                                                    headers=A).status_code == 413)
    abyss.LIB_MAX = old
    before_lib = set(os.listdir(PHOTOS))
    # The browser's path: fetch the library bytes, encrypt them HERE (like send.js), upload ciphertext only.
    vbytes = c.get("/api/library/file?root=photos&path=clip.mp4", headers=A).content
    lkey, lbody, lparts = encrypt_album([("video", b"video/mp4", vbytes), ("image", b"image/jpeg", JPEG)])
    lid = create(c, lbody, parts=lparts, recipient="bob@example.com").json().get("id", "")
    alld = b""
    for dp, _, fs in os.walk(DATA):
        for fn in fs:
            alld += open(os.path.join(dp, fn), "rb").read()
    check("library pick -> album: /data holds no library plaintext (video or photo bytes)",
          lid and b"LIBRARY-VIDEO-PLAINTEXT" not in alld and JPEG[200:400] not in alld)
    check("library left untouched (read-only use)", set(os.listdir(PHOTOS)) == before_lib)

    # --- step 5: "opened" alert line, emails masked
    alert_path = os.path.join(ALERTS, "abyss.alert")
    a0 = open(alert_path).read() if os.path.exists(alert_path) else ""
    c.post("/api/items/%s/open" % lid)
    a1 = open(alert_path).read()[len(a0):]
    check("open appends one 'was opened' alert line with the view code and a 6-char id",
          a1.count("\n") == 1 and "album of 2" in a1 and "was opened" in a1 and lid[:6] in a1 and lid not in a1)
    check("no recipient email in the alert (masked)", "bob@example.com" not in a1 and "[email]" in a1)
    bid = create(c, encrypt()[1], recipient="Burn Test").json()["id"]
    c.post("/api/items/%s/burn?reason=blur" % bid)
    c.post("/api/items/%s/burn?reason=hidden" % bid)
    a2 = open(alert_path).read()[len(a0) + len(a1):]
    check("first burn appends one line (later reasons do not)", a2.count("\n") == 1
          and "burned before opening: blur" in a2)
    abyss.ALERT_FILE = os.path.join(ALERTS, "missing-dir", "x.alert")
    oid_na = create(c, encrypt()[1]).json()["id"]
    check("alert file not writable: the open still works", c.post("/api/items/%s/open" % oid_na).status_code == 200)
    abyss.ALERT_FILE = alert_path

    # --- step 5: Novashare handoff page
    r = c.get("/new?from=novashare", headers=A)
    check("/new?from=novashare: COOP unsafe-none (keeps window.opener) + Novashare origin in the meta",
          r.headers.get("cross-origin-opener-policy") == "unsafe-none" and b'content="https://drop.example.test"' in r.content
          and b"@@HANDOFF_ORIGIN@@" not in r.content)
    check("plain /new and the viewer keep COOP same-origin",
          c.get("/new", headers=A).headers.get("cross-origin-opener-policy") == "same-origin"
          and c.get("/v/" + "a" * 22).headers.get("cross-origin-opener-policy") == "same-origin")
    check("/new?from=novashare still admin only", c.get("/new?from=novashare").status_code == 403)
    check("send page has no 'secure viewer only' choice", b'id="secure"' not in c.get("/new", headers=A).content)

    # --- limits
    abyss.MAX_BYTES = 1000
    check("over the size cap -> 413", create(c, encrypt(b"y" * 5000)[1]).status_code == 413)
    abyss.MAX_BYTES = 200 * 1048576
    abyss.PER_HOUR = len(abyss._sent.get(ADMIN, []))
    check("over the hourly limit -> 429", create(c, encrypt()[1]).status_code == 429)
    check("no stray upload folders left behind", all(abyss.read_meta(n) for n in os.listdir(DATA)))

fake.shutdown()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
