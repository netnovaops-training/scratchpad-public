#!/usr/bin/env python3
"""test_trim.py - Abyss trimmer "Save to library" (trim.py), plain script like test_share.py, 2026-11-24 (T0999).

    docker build --target test -t abysstrim-sb-test . && docker run --rm abysstrim-sb-test python test_trim.py

Runs the app in-process (Starlette TestClient) with scratch folders; talks to nothing live. Checks: admin only (no
email, wrong email, no proxy secret -> 403, nothing written); size cap (Content-Length over the cap, a body longer
than it said, empty); only the listed extensions and real media bytes; name sanitising (accents, spaces, odd
characters, a long name, an empty name); path traversal in the name (../, absolute, backslashes, %2e%2e) stays in
OUT/YYYY/MM; no overwrite (-trim-2); a symlinked month folder pointing outside is refused; no .part files left; the
vendored Mediabunny file is byte for byte the pinned npm release. Prints PASS/FAIL per check; exit 1 if any fail.
"""
import hashlib
import os
import sys
import tempfile
import time

ADMIN = "jason@example.test"
TEST_PROXY = "proxy-test-" + "p" * 24
DATA = tempfile.mkdtemp(prefix="abyss-trim-test-")
OUTSIDE = tempfile.mkdtemp(prefix="abyss-trim-outside-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": ADMIN, "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1",
                   "ABYSS_PUBLIC_URL": "https://abyss.example.test", "ABYSS_SWEEP_SECONDS": "3600",
                   "ABYSS_PROXY_SECRET": TEST_PROXY, "ABYSS_IP_LIMIT": "100000", "ABYSS_FIND_AUTO": "0",
                   "ABYSS_TRIM_MAX_MB": "1"})
os.environ.pop("ABYSS_FIND", None)
os.environ.pop("ABYSS_TRIM_OUT", None)

import app as abyss                                       # noqa: E402  (env first)
import trim                                               # noqa: E402
from starlette.testclient import TestClient               # noqa: E402

# Mediabunny 1.65.2, dist/bundles/mediabunny.min.mjs from the npm tarball (integrity sha512-goZpibvo...LW7bA==).
MEDIABUNNY_SHA256 = "08149edcc8cf980da65d94a0a54a8fc0fa85a65f89b66f55c906f33618363919"
ok_all = True
ADMIN_H = {"X-Auth-Email": ADMIN, "X-Abyss-Proxy": TEST_PROXY}
OUT = os.path.join(DATA, "trimmed-out")
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 2000
WEBM = b"\x1aE\xdf\xa3" + b"\x00" * 2000


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


def files():
    """Every file under OUT, relative, with '/' separators."""
    out = []
    for d, _, fs in os.walk(OUT):
        out += [os.path.relpath(os.path.join(d, f), OUT).replace(os.sep, "/") for f in fs]
    return sorted(out)


def month():
    t = time.localtime()
    return "%04d/%02d" % (t.tm_year, t.tm_mon)


def save(c, body, name="clip.mp4", ext="mp4", h=None, **kw):
    hd = dict(ADMIN_H if h is None else h)
    hd.update({"X-Abyss-Name": name, "X-Abyss-Ext": ext, "Content-Type": "application/octet-stream"})
    return c.post("/api/trim/save", content=body, headers=hd, **kw)


check("defaults: output folder is <ABYSS_DATA>/trimmed-out", trim.OUT == OUT, trim.OUT)
check("defaults: cap from ABYSS_TRIM_MAX_MB", trim.MAX_BYTES == 1048576)
check("defaults: the staging folder is not made at start (only on the first save)", not os.path.exists(OUT))

with TestClient(abyss.app, headers={"Origin": "https://abyss.example.test"}) as c:   # browsers send Origin (#8c)
    # ---- admin only (gate + handler); nothing written for a refusal
    r1 = save(c, MP4, h={})
    r2 = save(c, MP4, h={"X-Auth-Email": "someone@example.test", "X-Abyss-Proxy": TEST_PROXY})
    r3 = save(c, MP4, h={"X-Auth-Email": ADMIN})                                  # no proxy secret: claimed email ignored
    r4 = save(c, MP4, h={"X-Auth-Email": ADMIN, "X-Abyss-Proxy": "wrong" * 7})
    check("admin only: no email / other email / no proxy secret / wrong secret -> 403",
          [r.status_code for r in (r1, r2, r3, r4)] == [403] * 4, [r.status_code for r in (r1, r2, r3, r4)])
    check("admin only: nothing written for a refused save", files() == [], files())
    import trim as t2
    from starlette.requests import Request
    scope = {"type": "http", "method": "POST", "path": "/api/trim/save", "headers": [(b"x-auth-email", ADMIN.encode())],
             "query_string": b"", "client": ("127.0.0.1", 1)}
    import asyncio
    rr = asyncio.run(t2.save(Request(scope)))
    check("admin only: the handler itself refuses without the proxy secret (not only the gate)", rr.status_code == 403)
    rc = save(c, MP4, h=dict(ADMIN_H, **{"Sec-Fetch-Site": "cross-site"}))
    check("cross-site POST refused", rc.status_code == 403)

    # ---- a good save
    r = save(c, MP4, name="Holiday%20clip.mp4")
    j = r.json()
    want = "%s/Holiday clip-trim.mp4" % month()
    check("save: 201, Trimmed/YYYY/MM/<name>-trim.mp4, size", r.status_code == 201 and j.get("saved") == "Trimmed/" + want
          and j.get("size") == len(MP4), j)
    check("save: the bytes on disk are the clip, byte for byte",
          open(os.path.join(OUT, *want.split("/")), "rb").read() == MP4)
    check("save: file mode 640", (os.stat(os.path.join(OUT, *want.split("/"))).st_mode & 0o777) == 0o640)
    r = save(c, MP4, name="Holiday%20clip.mp4")
    check("no overwrite: the same name again -> -trim-2", r.status_code == 201
          and r.json().get("saved") == "Trimmed/%s/Holiday clip-trim-2.mp4" % month(), r.json())
    r = save(c, MP4, name="Holiday%20clip-trim.mp4")
    check("a name already ending -trim is not doubled (-trim-3)",
          r.json().get("saved") == "Trimmed/%s/Holiday clip-trim-3.mp4" % month(), r.json())
    r = save(c, WEBM, name="cat.webm", ext="webm")
    check("WebM saves as .webm", r.status_code == 201 and r.json()["saved"].endswith("/cat-trim.webm"), r.json())

    # ---- size cap
    big = MP4 + b"\x00" * (1048576)
    r = save(c, big)
    check("size cap: over ABYSS_TRIM_MAX_MB -> 413", r.status_code == 413, r.status_code)
    r = save(c, b"", name="e.mp4")
    check("empty clip -> 400", r.status_code == 400, r.status_code)

    def lying():                                           # chunked body: no Content-Length at all
        yield MP4
    r = save(c, lying())
    check("no Content-Length (chunked) -> 411", r.status_code == 411, r.status_code)
    n_before = len(files())

    # A Content-Length smaller than the body: the server must stop at the stated size.
    async def app_call():
        sent = {"n": 0}
        body = MP4 + b"\x00" * 5000

        async def receive():
            if sent["n"] == 0:
                sent["n"] = 1
                return {"type": "http.request", "body": body[:1000], "more_body": True}
            if sent["n"] == 1:
                sent["n"] = 2
                return {"type": "http.request", "body": body[1000:], "more_body": False}
            return {"type": "http.disconnect"}
        msgs = []

        async def send(m):
            msgs.append(m)
        hdr = [(b"x-auth-email", ADMIN.encode()), (b"x-abyss-proxy", TEST_PROXY.encode()), (b"x-abyss-name", b"liar.mp4"),
               (b"x-abyss-ext", b"mp4"), (b"content-length", str(len(MP4)).encode()),
               (b"origin", b"https://abyss.example.test")]   # browsers send Origin on a POST (audit #8c)
        await abyss.app({"type": "http", "method": "POST", "path": "/api/trim/save", "raw_path": b"/api/trim/save",
                         "headers": hdr, "query_string": b"", "client": ("127.0.0.1", 1), "server": ("t", 80),
                         "scheme": "http", "http_version": "1.1", "root_path": ""}, receive, send)
        return [m for m in msgs if m["type"] == "http.response.start"][0]["status"]
    st = asyncio.run(app_call())
    check("body longer than its Content-Length -> 413, nothing kept", st == 413 and len(files()) == n_before, st)

    # ---- kinds
    r = save(c, MP4, name="x.exe", ext="exe")
    check("extension not on the list -> 400", r.status_code == 400)
    r = save(c, b"<html>" + b"A" * 3000, name="fake.mp4", ext="mp4")
    check("bytes that aren't an MP4 -> 400, nothing kept", r.status_code == 400 and len(files()) == n_before)
    r = save(c, MP4, name="x.mp4", ext="../mp4")
    check("extension with a path -> 400", r.status_code == 400)

    # ---- name sanitising
    cases = [("Caf%C3%A9%20d%C3%A9j%C3%A0.mov", "Cafe deja", "mov"),
             ("we!rd%3Cname%3E*%3F%7C.mp4", "we_rd_name", "mp4"),
             ("." * 5 + "hidden.mp4", "hidden", "mp4"),
             ("%F0%9F%98%80%F0%9F%98%80.mp4", "clip", "mp4"),
             ("", "clip", "mp4"),
             ("a" * 300 + ".mp4", "a" * 80, "mp4")]
    for raw, stem, ext in cases:
        body = MP4 if ext != "mov" else b"\x00\x00\x00\x14ftypqt  \x00\x00\x02\x00qt  " + b"\x00" * 2000
        r = save(c, body, name=raw, ext=ext)
        got = (r.json() or {}).get("saved", "")
        check("name %r -> %r" % (raw[:24], stem[:24]), r.status_code == 201 and got.startswith("Trimmed/%s/%s-trim" % (month(), stem)), got)

    # ---- traversal: whatever the name, the file lands in OUT/YYYY/MM and nowhere else
    trav = ["../../etc/passwd", "..%2F..%2Fescape.mp4", "%2e%2e%2f%2e%2e%2fx.mp4", "/abs/olute.mp4",
            "..\\..\\win.mp4", "sub/dir/../../up.mp4", "%00nul.mp4", "a/../../../../../../tmp/x"]
    ok = True
    for raw in trav:
        r = save(c, MP4, name=raw)
        got = (r.json() or {}).get("saved", "")
        ok &= r.status_code == 201 and got.startswith("Trimmed/%s/" % month()) and "/" not in got[len("Trimmed/%s/" % month()):] \
            and ".." not in got
    outside = [f for f in os.listdir(DATA) if f != "trimmed-out" and not f.startswith(("items", "albums", "album-grants", "meta"))]
    check("traversal names all land in OUT/YYYY/MM, no '..', nothing outside OUT", ok and not os.listdir(OUTSIDE), outside)
    check("every file is under OUT/YYYY/MM (no other folders made)", all(f.startswith(month() + "/") for f in files()))
    check("no .part files left behind", not any("/.part-" in "/" + f for f in files()))

    # ---- a symlinked month folder that points outside OUT is refused
    y, m = month().split("/")
    md = os.path.join(OUT, y, m)
    moved = md + ".real"
    os.rename(md, moved)
    os.symlink(OUTSIDE, md)
    r = save(c, MP4, name="sym.mp4")
    check("symlinked month folder outside OUT -> 503, nothing written outside", r.status_code == 503 and not os.listdir(OUTSIDE),
          r.status_code)
    os.unlink(md)
    os.rename(moved, md)

    # ---- not set up
    keep = trim.OUT
    trim.OUT = os.path.join(DATA, "missing-folder")
    r = save(c, MP4)
    check("output folder missing -> 503 with plain words", r.status_code == 503 and "isn't set up" in r.json().get("error", ""))
    trim.OUT = keep

    # ---- pages load the trimmer; the vendored library is the pinned release
    pg = c.get("/new", headers=ADMIN_H).text
    check("/new loads trim.css + trim.js", "/static/trim.js" in pg and "/static/trim.css" in pg)
    al = c.get("/album/", headers=ADMIN_H).text
    check("/album/ loads trim.css + trim.js", "/static/trim.js" in al and "/static/trim.css" in al)
    js = c.get("/static/mediabunny.js")
    check("/static/mediabunny.js served as JavaScript", js.status_code == 200 and js.headers["content-type"].startswith("text/javascript"))
    check("vendored Mediabunny = the pinned 1.65.2 release byte for byte", hashlib.sha256(js.content).hexdigest() == MEDIABUNNY_SHA256)
    check("CSP unchanged: script-src 'self' only (no CDN)", "script-src 'self';" in js.headers.get("content-security-policy", ""))

print("ALL PASS" if ok_all else "SOME FAILED")
sys.exit(0 if ok_all else 1)
