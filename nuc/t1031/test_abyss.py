#!/usr/bin/env python3
"""test_abyss.py - Abyss step 1-2 + 3b + 5 + Stream/audit batch + step 3 Find test (plain script, no pytest), 2026-11-24.

    docker build --target test -t abyss-sandbox-test ~/sandbox/abyss && docker run --rm abyss-sandbox-test

Runs the app in-process (Starlette TestClient, lifespan on) with a scratch data folder and a fake Shlink
server on 127.0.0.1. Talks to nothing live. Prints PASS/FAIL per check; exit code 1 if any fail.
2026-11-24 batch: the client wrapper PC adds Caddy's proxy secret to admin requests and each item's open proof
(HKDF of its key) to /open, /burn, /passed and /stream, like Caddy and the viewer do; a fake abyss-rb member
(supervisor API + a fake websockify) runs in-process for the Stream checks.
PIN batch (same day): split-key PIN items (K1 in the link, K2 + PBKDF2 verifier as the first 64 body bytes): wrong
tries counted without spending, 5 burn, the right PIN releases K2 once, compare_digest, K2 never logged, per-address
limit, Stream + PIN (K2 only to the member), old passphrase and pre-batch items still open.
"""
import base64
import contextlib
import hashlib
import io as _sio
import time
import json
import os
import socket
import stat
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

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

# Throwaway test values, built here so no literal in the repo looks like a key (gitleaks).
TEST_PROXY = "proxy-test-" + "p" * 24
TEST_RB = "rb-test-" + "r" * 32
DATA = tempfile.mkdtemp(prefix="abyss-test-")
os.environ.update({"ABYSS_DATA": DATA, "ABYSS_ADMIN_EMAILS": "Other@Example.test, " + ADMIN,
                   "ABYSS_ALLOWED_PEERS": "testclient,127.0.0.1", "ABYSS_PUBLIC_URL": "https://abyss.example.test",
                   "ABYSS_SHLINK_URL": "http://127.0.0.1:%d" % fake.server_port, "ABYSS_SHLINK_KEY": FAKE_KEY,
                   "ABYSS_SWEEP_SECONDS": "3600", "ABYSS_PROXY_SECRET": TEST_PROXY,
                   "ABYSS_IP_LIMIT": "100000", "ABYSS_RB_SECRET": TEST_RB,
                   "ABYSS_RB_NET": "10.251.31.0/24"})
PROXY = {"X-Abyss-Proxy": TEST_PROXY}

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
# Step 3 "Find" (2026-11-24): three sources. nas-pictures = a plain folder; pc-documents = a REMOTE folder ("!") that
# is not mounted (offline: a sleeping PC); pi-downloads = a REMOTE folder that the test marks as mounted by hand.
FIND = tempfile.mkdtemp(prefix="abyss-find-")
FNAS = os.path.join(FIND, "nas")
FPC = os.path.join(FIND, "pc")
FPI = os.path.join(FIND, "pi")
for d in ("taxes/2025", ".private", "@eaDir", "$RECYCLE.BIN", "node_modules/x"):
    os.makedirs(os.path.join(FNAS, d))
os.makedirs(FPC)
os.makedirs(os.path.join(FPI, "metube"))
FPDF = b"%PDF-1.7\nFIND-PDF-PLAINTEXT-" + b"p" * 3000 + b"\n%%EOF"
FCLIP = b"\x00\x00\x00\x18ftypmp42" + b"FIND-VIDEO-PLAINTEXT" * 300
open(os.path.join(FNAS, "taxes", "2025", "Tax-Return_2025.pdf"), "wb").write(FPDF)
open(os.path.join(FNAS, "holiday clip.mp4"), "wb").write(FCLIP)
open(os.path.join(FNAS, "sunset.jpg"), "wb").write(JPEG)
open(os.path.join(FNAS, "notes.docx"), "wb").write(b"PK-FIND-DOCX")
open(os.path.join(FNAS, "movie.mkv"), "wb").write(b"MKV-NOT-SENDABLE")
open(os.path.join(FNAS, "setup.exe"), "wb").write(b"MZ")
open(os.path.join(FNAS, "old-scan.pdf"), "wb").write(b"%PDF-1.4 old")
os.utime(os.path.join(FNAS, "old-scan.pdf"), (1588636800, 1588636800))              # 2020-05-05 00:00 UTC
open(os.path.join(FNAS, ".private", "hidden.pdf"), "wb").write(b"%PDF hidden")
open(os.path.join(FNAS, "@eaDir", "thumb.jpg"), "wb").write(JPEG)
open(os.path.join(FNAS, "$RECYCLE.BIN", "gone.pdf"), "wb").write(b"%PDF gone")
open(os.path.join(FNAS, "node_modules", "x", "pkg.pdf"), "wb").write(b"%PDF dep")
open(os.path.join(FNAS, "~$lock.docx"), "wb").write(b"lock")
open(os.path.join(OUTSIDE, "secret.pdf"), "wb").write(b"%PDF OUTSIDE-SECRET")
os.symlink(os.path.join(OUTSIDE, "secret.pdf"), os.path.join(FNAS, "evil.pdf"))
os.symlink(OUTSIDE, os.path.join(FNAS, "outlink"))
os.symlink(os.path.join(FNAS, ".private", "hidden.pdf"), os.path.join(FNAS, "tohidden.pdf"))
open(os.path.join(FPC, "pc-report.pdf"), "wb").write(b"%PDF pc")
open(os.path.join(FPI, "metube", "pi-song.mp3"), "wb").write(b"ID3-PI-SOUND")
os.environ.update({"ABYSS_FIND": "nas-pictures=%s,pc-documents=%s!,pi-downloads=%s!,Bad Name=/x,rel=not/abs"
                   % (FNAS, FPC, FPI), "ABYSS_FIND_DB": os.path.join(FIND, "index", "find.db"),
                   "ABYSS_FIND_AUTO": "0"})
ALERTS = tempfile.mkdtemp(prefix="abyss-alerts-")
os.environ.update({"ABYSS_LIBRARY": "photos=" + PHOTOS + ",Bad Name=/x,rel=not/abs",
                   "ABYSS_ALERT_FILE": os.path.join(ALERTS, "abyss.alert"),
                   "ABYSS_COUNTS_FILE": os.path.join(ALERTS, "abyss-counts.json"),
                   "ABYSS_HANDOFF_ORIGIN": "https://drop.example.test"})

import app as abyss                                       # noqa: E402  (env first)
from starlette.testclient import TestClient               # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (("  [" + extra + "]") if extra and not cond else ""), flush=True)


PLAIN = b"ABYSS-KNOWN-PLAINTEXT-" + b"x" * 4000 + b"-END"


KEYS = {}                                                  # ciphertext body -> item key (to compute the proof)
PROOFS = {}                                                # item id -> HKDF opener (hex), sent like the viewer does


def opener(key):
    """The viewer's X-Abyss-Proof: HKDF-SHA256(key, salt empty, info "abyss-open", 32 bytes), hex."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"abyss-open").derive(key).hex()


def proof_hash(key):
    return hashlib.sha256(bytes.fromhex(opener(key))).hexdigest()


def key_for(body):
    if body in KEYS:
        return KEYS[body]
    for b, k in KEYS.items():                              # a cut or padded body (partial-upload checks)
        if len(body) > 40 and (b.startswith(body[:40])):
            return k
    return None


def encrypt(plain=PLAIN, mime=b"image/png"):
    """Like send.js: iv | AES-256-GCM(u16 len | mime | file)."""
    key = AESGCM.generate_key(256)
    iv = os.urandom(12)
    ct = AESGCM(key).encrypt(iv, len(mime).to_bytes(2, "big") + mime + plain, None)
    KEYS[iv + ct] = key
    return key, iv + ct


def pin_verifier(pin, salt):
    """Like send.js / view.js: PBKDF2-SHA256(PIN, salt, 600 000), 32 bytes."""
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600000).derive(pin.encode())


def split_key(k1, k2):
    """A PIN item's content key: HKDF-SHA256(K1 || K2, salt empty, info "abyss-content-v2")."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"abyss-content-v2").derive(k1 + k2)


def encrypt_pin(pin="123456", plain=PLAIN, mime=b"image/png"):
    """Like send.js with a PIN: K1 in the link, K2 + verifier as the first 64 body bytes, salt in the meta."""
    k1, k2, salt = os.urandom(32), os.urandom(32), os.urandom(16)
    iv = os.urandom(12)
    ct = iv + AESGCM(split_key(k1, k2)).encrypt(iv, len(mime).to_bytes(2, "big") + mime + plain, None)
    body = k2 + pin_verifier(pin, salt) + ct
    KEYS[body] = k1                                        # the open proof is made from K1
    return {"k1": k1, "k2": k2, "salt": salt, "ct": ct, "body": body, "pin": {"salt": salt.hex(), "iter": 600000}}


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
    KEYS[body] = key
    return key, body, parts


def create(c, body, email=ADMIN, **kw):
    key = key_for(body)
    if key and "proof" not in kw:
        kw["proof"] = proof_hash(key)
    h = {"X-Abyss-Meta": meta(**kw), "Content-Type": "application/octet-stream"}
    if email:
        h["X-Auth-Email"] = email
    r = c.post("/api/items", content=body, headers=h)
    if r.status_code == 200 and key:
        PROOFS[r.json()["id"]] = opener(key)
    return r


import re as _re                                          # noqa: E402
_ITEM_POST = _re.compile(r"^/api/items/([A-Za-z0-9_-]{22})/(open|burn|passed|stream)")


class PC(TestClient):
    """Adds what Caddy and the viewer add: the proxy secret on admin requests, the open proof on item POSTs, and
    what every browser adds: Origin on a POST (audit 2026-11-24 #8c; a member's Chromium sends http://abyss:8300)."""
    def __init__(self, *a, origin="https://abyss.example.test", **kw):
        super().__init__(*a, **kw)
        self.origin = origin

    def request(self, method, url, **kw):
        h = dict(kw.pop("headers", None) or {})
        if method.upper() not in ("GET", "HEAD", "OPTIONS"):
            h.setdefault("Origin", self.origin)
        if "X-Auth-Email" in h and "X-Abyss-Proxy" not in h:
            h.update(PROXY)
        m = _ITEM_POST.match(str(url))
        if m and "X-Abyss-Proof" not in h and m.group(1) in PROOFS:
            h["X-Abyss-Proof"] = PROOFS[m.group(1)]
        return super().request(method, url, headers=h, **kw)


def files_of(oid):
    d = os.path.join(DATA, oid)
    return sorted(os.listdir(d)) if os.path.isdir(d) else None


with PC(abyss.app) as c:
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
    # Audit 2026-11-24 #8c: duckdns.org is a public suffix, so a sibling app is "same-site": Origin must match exactly.
    for o in ("https://jellyfin.example.test", "https://abyss.example.test.evil.example", "http://abyss.example.test", "",
              "null"):
        check("POST with Origin %r refused -> 403 (exact Origin only)" % o, c.post("/api/items", content=body, headers={
            "X-Auth-Email": ADMIN, "X-Abyss-Meta": meta(), "Sec-Fetch-Site": "same-site", "Origin": o}).status_code == 403)
    check("a public item POST from a sibling Origin -> 403", c.post("/api/items/" + "a" * 22 + "/burn",
          headers={"Origin": "https://jellyfin.example.test"}).status_code == 403)
    check("GET needs no Origin (links, pages)", c.get("/healthz").status_code == 200)
    # Audit #11: the per-address PIN check reserves its hit in the same lock; a release gives it back.
    abyss._pin_ip_hits.pop("192.0.2.77", None)
    ok_all = all(abyss.pin_ip_ok("192.0.2.77") for _ in range(abyss.PIN_IP_LIMIT))
    check("PIN address limit: %d reservations pass, the next is refused" % abyss.PIN_IP_LIMIT,
          ok_all and not abyss.pin_ip_ok("192.0.2.77"))
    abyss.pin_ip_release("192.0.2.77")
    check("PIN address limit: a released reservation frees one try", abyss.pin_ip_ok("192.0.2.77")
          and not abyss.pin_ip_ok("192.0.2.77"))
    abyss._pin_ip_hits.pop("192.0.2.77", None)

    # --- create, with the Shlink call
    r = create(c, body)
    j = r.json()
    oid = j.get("id", "")
    check("create -> 200 with a 128-bit id", r.status_code == 200 and abyss.ID_RE.match(oid))
    check("create returns the Shlink short URL", j.get("link") == SHORT and j.get("short") is True)
    sc = shlink_calls[-1] if shlink_calls else {}
    b = sc.get("body", {})
    check("Shlink called at /rest/v3/short-urls with the API key", sc.get("path") == "/rest/v3/short-urls" and sc.get("key_ok"))
    check("Shlink body: NO maxVisits (audit 5), findIfExists false, tag abyss, validUntil, longUrl",
          "maxVisits" not in b and b.get("findIfExists") is False and b.get("tags") == ["abyss"]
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
    cnt = json.load(open(os.path.join(ALERTS, "abyss-counts.json")))      # /home's Abyss card: counts only
    check("counts file: numbers only", set(cnt) == {"waiting", "opened_24h", "burned_24h", "at"}
          and all(isinstance(v, int) for v in cnt.values()) and cnt["opened_24h"] >= 1)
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

    # --- step 3 "Find" (2026-11-24): search by name/type/date across sources, offline sources, traversal per source
    F = abyss.find
    check("find sources: only valid name=/abs pairs kept, '!' = remote", F.SOURCES == {
        "nas-pictures": {"path": os.path.realpath(FNAS), "remote": False},
        "pc-documents": {"path": os.path.realpath(FPC), "remote": True},
        "pi-downloads": {"path": os.path.realpath(FPI), "remote": True}})
    real_mounts = F._mountpoints
    F._mountpoints = lambda: real_mounts() | {os.path.realpath(FPI), os.path.realpath(FPC)}   # first run: both "mounted"
    st1 = F.rebuild()
    check("find index built; remote sources online while mounted", st1 == {"nas-pictures": "online",
          "pc-documents": "online", "pi-downloads": "online"}, str(st1))
    F._mountpoints = lambda: real_mounts() | {os.path.realpath(FPI)}                          # the PC goes to sleep
    F._probe.clear()
    st2 = F.rebuild()
    check("PC not mounted -> offline at index time, no error", st2.get("pc-documents") == "offline", str(st2))
    pnow, calls = F._probe_now, {"n": 0}

    def flaky(n):                                               # the Pi drops off DURING its walk
        if n == "pi-downloads":
            calls["n"] += 1
            return "online" if calls["n"] == 1 else "offline"
        return pnow(n)
    F._probe_now = flaky
    F._probe.clear()
    st3 = F.rebuild()
    F._probe_now = pnow
    F._probe.clear()
    import sqlite3 as _sq
    kept = _sq.connect(F.DB).execute("SELECT count(*), (SELECT note FROM sources WHERE name='pi-downloads') FROM files "
                                     "WHERE src='pi-downloads'").fetchone()
    check("source offline after its walk -> walk not trusted, last full index kept",
          st3.get("pi-downloads") == "offline" and kept[0] == 1 and "during the walk" in kept[1], str((st3, kept)))
    F.rebuild()                                                 # back to normal for the checks below
    for path, kw in (("/api/library/find", {}), ("/api/library/find/thumb", {"src": "nas-pictures", "path": "sunset.jpg"}),
                     ("/api/library/find/file", {"src": "nas-pictures", "path": "holiday clip.mp4"})):
        check("find %s: no admin -> 403 (no header, non-admin, admin header without the proxy secret)" % path,
              c.get(path, params=kw).status_code == 403
              and c.get(path, params=kw, headers={"X-Auth-Email": "someone@example.test"}).status_code == 403
              and c.get(path, params=kw, headers={"X-Auth-Email": ADMIN, "X-Abyss-Proxy": "wrong"}).status_code == 403)
    check("find: no write route (POST/PUT/DELETE -> 405)", all(
        getattr(c, m)("/api/library/find" + s, headers=A).status_code == 405
        for m in ("post", "put", "delete") for s in ("", "/file")))
    j = c.get("/api/library/find", headers=A).json()
    names = sorted(x["name"] for x in j["items"])
    check("find lists every file type, newest first, across sources", names == sorted([
        "Tax-Return_2025.pdf", "holiday clip.mp4", "sunset.jpg", "notes.docx", "movie.mkv", "setup.exe",
        "old-scan.pdf", "pc-report.pdf", "pi-song.mp3"]), str(names))
    check("find skips hidden, @eaDir, $RECYCLE.BIN, node_modules, ~$ lock files and every symlink",
          not {"hidden.pdf", "thumb.jpg", "gone.pdf", "pkg.pdf", "~$lock.docx", "evil.pdf", "tohidden.pdf",
               "secret.pdf"} & set(names))
    check("find rows carry src/path/name/kind/size/mtime/sendable/offline", all(
        {"src", "path", "name", "kind", "size", "mtime", "sendable", "thumb", "too_big", "offline"} <= set(x)
        for x in j["items"]))
    srcs = {s["name"]: s["state"] for s in j["sources"]}
    check("find sources report offline for the sleeping PC", srcs == {"nas-pictures": "online",
          "pc-documents": "offline", "pi-downloads": "online"}, str(srcs))
    pcrow = [x for x in j["items"] if x["name"] == "pc-report.pdf"]
    check("offline source keeps its last index rows, flagged offline", pcrow and pcrow[0]["offline"] is True)

    def q(**kw):
        return [x["name"] for x in c.get("/api/library/find", params=kw, headers=A).json()["items"]]
    check("find search by name word (case-insensitive)", q(q="tax") == ["Tax-Return_2025.pdf"])
    check("find search by word prefix and two words (AND)", q(q="retu 2025") == ["Tax-Return_2025.pdf"]
          and q(q="holi") == ["holiday clip.mp4"])
    check("find search by folder word", q(q="taxes") == ["Tax-Return_2025.pdf"])
    check("find search with FTS syntax characters is safe", q(q='"* OR NEAR( -x') == []
          and c.get("/api/library/find", params={"q": "'; DROP TABLE files; --"}, headers=A).status_code == 200)
    check("find type filter: pdf", sorted(q(kind="pdf")) == ["Tax-Return_2025.pdf", "old-scan.pdf", "pc-report.pdf"])
    check("find type filter: video / photo / document / other",
          sorted(q(kind="video")) == ["holiday clip.mp4", "movie.mkv"] and q(kind="photo") == ["sunset.jpg"]
          and q(kind="document") == ["notes.docx"] and sorted(q(kind="other")) == ["pi-song.mp3", "setup.exe"])
    check("find date filter (from/to, inclusive day)", q(**{"from": "2020-05-01", "to": "2020-05-05"}) == ["old-scan.pdf"]
          and "old-scan.pdf" not in q(**{"from": "2020-05-06"}))
    check("find source filter", q(src="pi-downloads") == ["pi-song.mp3"])
    bad_paths_zip = ["../" + os.path.basename(OUTSIDE) + "/secret.pdf", "evil.pdf", "taxes/../../x.pdf", "notes.docx"]
    # --- T1016 (2026-11-24): From after To is swapped; per-chip counts; several picks zipped on the NUC
    jw = c.get("/api/library/find", params={"from": "2020-05-05", "to": "2020-05-01"}, headers=A).json()
    check("T1016 find: From after To is swapped (not 'nothing matches') and says so",
          [x["name"] for x in jw["items"]] == ["old-scan.pdf"] and jw.get("swapped") is True)
    jk = c.get("/api/library/find", params={"src": "pi-downloads"}, headers=A).json()
    js = c.get("/api/library/find", params={"kind": "pdf"}, headers=A).json()
    check("T1016 find: per-chip counts (kinds ignore the type chip, srcs ignore the source chip)",
          jk.get("kinds") == {"other": 1} and js.get("srcs") == {"nas-pictures": 2, "pc-documents": 1}
          and sum(c.get("/api/library/find", headers=A).json()["kinds"].values()) == len(names), str((jk.get("kinds"), js.get("srcs"))))
    import zipfile as _zf
    zp = [("src", "nas-pictures"), ("path", "taxes/2025/Tax-Return_2025.pdf"), ("src", "nas-pictures"),
          ("path", "holiday clip.mp4"), ("src", "pi-downloads"), ("path", "metube/pi-song.mp3")]
    r = c.get("/api/library/find/zip", params=zp, headers=A)
    zz = _zf.ZipFile(_sio.BytesIO(r.content)) if r.status_code == 200 else None
    check("T1016 find zip: 3 picks -> one .zip, members byte-identical, in order, STORED media, no-store",
          zz is not None and zz.testzip() is None
          and [i.filename for i in zz.infolist()] == ["Tax-Return_2025.pdf", "holiday clip.mp4", "pi-song.mp3"]
          and zz.read("Tax-Return_2025.pdf") == FPDF and zz.read("holiday clip.mp4") == FCLIP
          and zz.read("pi-song.mp3") == b"ID3-PI-SOUND" and all(i.compress_type == _zf.ZIP_STORED for i in zz.infolist())
          and r.headers["content-type"].startswith("application/zip") and r.headers.get("cache-control") == "no-store",
          str(r.status_code))
    r = c.get("/api/library/find/zip", params=[("src", "nas-pictures"), ("path", "sunset.jpg")] * 2, headers=A)
    check("T1016 find zip: the same name twice -> 'sunset.jpg' + 'sunset (2).jpg'", r.status_code == 200
          and _zf.ZipFile(_sio.BytesIO(r.content)).namelist() == ["sunset.jpg", "sunset (2).jpg"])
    check("T1016 find zip: no admin -> 403", c.get("/api/library/find/zip", params=zp).status_code == 403
          and c.get("/api/library/find/zip", params=zp, headers={"X-Auth-Email": "x@example.test"}).status_code == 403)
    zcodes = [c.get("/api/library/find/zip", params=[("src", "nas-pictures"), ("path", "sunset.jpg"), ("src", "nas-pictures"),
              ("path", bp)], headers=A).status_code for bp in bad_paths_zip]
    check("T1016 find zip: one bad path refuses the whole zip (traversal 400, symlink out 400, not sendable 415, offline 503)",
          zcodes == [400, 400, 400, 415], str(zcodes))
    check("T1016 find zip: offline source -> 503; unpaired or none -> 400; over 20 -> 400",
          c.get("/api/library/find/zip", params=[("src", "pc-documents"), ("path", "pc-report.pdf")], headers=A).status_code == 503
          and c.get("/api/library/find/zip", params=[("src", "nas-pictures")], headers=A).status_code == 400
          and c.get("/api/library/find/zip", headers=A).status_code == 400
          and c.get("/api/library/find/zip", params=[("src", "nas-pictures"), ("path", "sunset.jpg")] * 21, headers=A).status_code == 400)
    old_lm = abyss.LIB_MAX
    abyss.LIB_MAX = len(FPDF) + 10
    zr = c.get("/api/library/find/zip", params=zp[:4], headers=A).status_code
    abyss.LIB_MAX = old_lm
    check("T1016 find zip: over LIB_MAX in all -> 413", zr == 413, str(zr))
    zjs = open(os.path.join(os.path.dirname(os.path.abspath(abyss.__file__)), "static", "zip.js"), "rb").read()
    check("T1016 static/zip.js is the pinned file (sha256; change it on purpose, then update this pin)",
          hashlib.sha256(zjs).hexdigest() == "a565555627d47f8869ac90db3104c46165c614988a5ae808f72bb5df2fc49735" and b"http" not in zjs.split(b"use strict")[1], hashlib.sha256(zjs).hexdigest())
    snd = {x["name"]: x["sendable"] for x in j["items"]}
    check("sendable = photos/videos the browser plays, PDFs, sounds only", snd["Tax-Return_2025.pdf"] and snd["sunset.jpg"]
          and snd["holiday clip.mp4"] and snd["pi-song.mp3"] and not snd["notes.docx"] and not snd["movie.mkv"]
          and not snd["setup.exe"])
    r = c.get("/api/library/find/file", params={"src": "nas-pictures", "path": "taxes/2025/Tax-Return_2025.pdf"}, headers=A)
    check("find file -> exact PDF bytes, application/pdf, no-store", r.status_code == 200 and r.content == FPDF
          and r.headers["content-type"].startswith("application/pdf") and r.headers.get("cache-control") == "no-store")
    r = c.get("/api/library/find/file", params={"src": "pi-downloads", "path": "metube/pi-song.mp3"}, headers=A)
    check("find file from the (mounted) Pi source -> bytes, audio/mpeg", r.status_code == 200 and r.content == b"ID3-PI-SOUND"
          and r.headers["content-type"].startswith("audio/mpeg"))
    r = c.get("/api/library/find/file", params={"src": "pc-documents", "path": "pc-report.pdf"}, headers=A)
    check("find file from the offline PC -> 503 offline (not an error page, not a hang)", r.status_code == 503
          and "offline" in r.json().get("error", ""))
    check("find file: not sendable -> 415 (docx, mkv, exe)", all(c.get("/api/library/find/file", params={
        "src": "nas-pictures", "path": p}, headers=A).status_code == 415 for p in ("notes.docx", "movie.mkv", "setup.exe")))
    bad_paths = ["../" + os.path.basename(OUTSIDE) + "/secret.pdf", "/etc/passwd.pdf", "taxes/../../x.pdf",
                 "taxes\\2025\\Tax-Return_2025.pdf", "taxes/2025/Tax-Return_2025.pdf\x00.pdf", "", ".private/hidden.pdf",
                 "@eaDir/thumb.jpg", "$RECYCLE.BIN/gone.pdf", "./sunset.jpg", "taxes//2025/Tax-Return_2025.pdf"]
    for s in ("nas-pictures", "pc-documents", "pi-downloads"):
        codes = [c.get("/api/library/find/file", params={"src": s, "path": bp}, headers=A).status_code for bp in bad_paths]
        check("find traversal refused on %s (.., absolute, backslash, NUL, empty, hidden, //) -> 400" % s,
              all(x == 400 for x in codes), str(codes))
    codes = [c.get("/api/library/find/file", params={"src": "nas-pictures", "path": p}, headers=A).status_code
             for p in ("evil.pdf", "outlink/secret.pdf", "tohidden.pdf")]
    check("find symlinks refused (file out, folder out, into a hidden folder)", all(x == 400 for x in codes), str(codes))
    check("find unknown source -> 404", c.get("/api/library/find/file", params={"src": "nope", "path": "a.pdf"},
          headers=A).status_code == 404)
    old = abyss.LIB_MAX
    abyss.LIB_MAX = 1000
    r = c.get("/api/library/find/file", params={"src": "nas-pictures", "path": "holiday clip.mp4"}, headers=A)
    too = [x for x in c.get("/api/library/find", params={"q": "holiday"}, headers=A).json()["items"]]
    abyss.LIB_MAX = old
    check("find size cap -> 413 and the row says too_big", r.status_code == 413 and too and too[0]["too_big"])
    r = c.get("/api/library/find/thumb", params={"src": "nas-pictures", "path": "sunset.jpg"}, headers=A)
    check("find thumbnail: small JPEG, no-store", r.status_code == 200 and r.content[:2] == b"\xff\xd8"
          and len(r.content) < len(JPEG) and r.headers.get("cache-control") == "no-store")
    check("find thumbnail: PDF -> 415", c.get("/api/library/find/thumb", params={"src": "nas-pictures",
          "path": "taxes/2025/Tax-Return_2025.pdf"}, headers=A).status_code == 415)
    real_probe = F._probe_now
    F._probe_now = lambda n: (time.sleep(6), "online")[1]          # a hung mount
    F._probe.clear()
    t0 = time.time()
    hung = F.probe("pi-downloads")
    F._probe_now = real_probe
    check("a hung mount probe answers 'offline' within ~3 s", hung == "offline" and time.time() - t0 < 4.5)
    time.sleep(3.2)                                                # let the stuck probe thread finish
    F._probe.clear()
    tdb = _sq.connect(F.DB)                                     # the next build (Gallery) writes tags like this
    tdb.executemany("INSERT INTO tags VALUES (?,?,?,?,?)", [("nas-pictures", "sunset.jpg", "sunset", "ai", 0.91),
                    ("nas-pictures", "gone-away.jpg", "beach", "synology", 1.0)])
    tdb.commit()
    tdb.close()
    F.rebuild()
    tags = _sq.connect(F.DB).execute("SELECT src, path, tag, tag_source, score FROM tags").fetchall()
    check("tags table: rows survive a rebuild while their file exists; a vanished file's tags are dropped",
          tags == [("nas-pictures", "sunset.jpg", "sunset", "ai", 0.91)], str(tags))
    idx = open(F.DB, "rb").read()
    check("index holds names only, never file contents; lives outside /data",
          b"FIND-PDF-PLAINTEXT" not in idx and b"FIND-VIDEO-PLAINTEXT" not in idx and b"Tax-Return_2025" in idx
          and not os.path.realpath(F.DB).startswith(os.path.realpath(DATA)))
    # The browser's path: fetch the found PDF + video, encrypt them HERE (like send.js), upload ciphertext only.
    pdfb = c.get("/api/library/find/file", params={"src": "nas-pictures", "path": "taxes/2025/Tax-Return_2025.pdf"},
                 headers=A).content
    vidb = c.get("/api/library/find/file", params={"src": "nas-pictures", "path": "holiday clip.mp4"}, headers=A).content
    fkey, fbody, fparts = encrypt_album([("document", b"application/pdf", pdfb), ("video", b"video/mp4", vidb)])
    fid = create(c, fbody, parts=fparts, type="document").json().get("id", "")
    alld = b""
    for dp, _, fs in os.walk(DATA):
        for fn in fs:
            alld += open(os.path.join(dp, fn), "rb").read()
    check("find pick (PDF + video) -> album: /data holds no plaintext", fid and b"FIND-PDF-PLAINTEXT" not in alld
          and b"FIND-VIDEO-PLAINTEXT" not in alld)
    check("find sources left untouched (read-only use)", sorted(os.listdir(FNAS)) == sorted(
        ["taxes", ".private", "@eaDir", "$RECYCLE.BIN", "node_modules", "holiday clip.mp4", "sunset.jpg", "notes.docx",
         "movie.mkv", "setup.exe", "old-scan.pdf", "~$lock.docx", "evil.pdf", "outlink", "tohidden.pdf"]))
    F._mountpoints = real_mounts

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
    abyss.PER_HOUR = 10 ** 6

    # ================= 2026-11-24 batch: audit fixes =================
    r = c.get("/healthz")
    check("audit 11: HSTS max-age=31536000 on every answer", r.headers.get("strict-transport-security") == "max-age=31536000")
    pp = c.get("/v/" + "a" * 22).headers.get("permissions-policy", "")
    check("Permissions-Policy has display-capture=() and picture-in-picture=()",
          "display-capture=()" in pp and "picture-in-picture=()" in pp)
    # audit 8: X-Auth-Email only with Caddy's proxy secret
    check("audit 8: X-Auth-Email without the proxy secret -> not admin (403)",
          c.get("/new", headers={"X-Auth-Email": ADMIN, "X-Abyss-Proxy": ""}).status_code == 403
          and c.get("/api/items", headers={"X-Auth-Email": ADMIN, "X-Abyss-Proxy": "wrong"}).status_code == 403
          and c.get("/new", headers={"X-Auth-Email": ADMIN}).status_code == 200)
    # audit 3: open proof
    kp, bp = encrypt()
    check("audit 3: create without a proof -> 400", create(c, bp, proof="").status_code == 400)
    pid = create(c, bp).json()["id"]
    mp = json.load(open(os.path.join(DATA, pid, "meta.json")))
    check("meta stores only sha256(HKDF(key)), not the key or the HKDF value",
          mp.get("proof") == proof_hash(kp) and opener(kp) not in json.dumps(mp))
    r = c.post("/api/items/%s/open" % pid, headers={"X-Abyss-Proof": ""})
    check("open without proof -> 403 bad-key, view NOT spent", r.status_code == 403 and r.json().get("state") == "bad-key"
          and "blob" in files_of(pid) and c.get("/api/items/" + pid).json().get("state") == "ready")
    wrong = opener(AESGCM.generate_key(256))
    check("open with a wrong key's proof (a cut-off key) -> 403, not spent",
          c.post("/api/items/%s/open" % pid, headers={"X-Abyss-Proof": wrong}).status_code == 403 and "blob" in files_of(pid))
    check("burn without the proof -> 403 (nobody without the key can burn it)",
          c.post("/api/items/%s/burn?reason=blur" % pid, headers={"X-Abyss-Proof": wrong}).status_code == 403
          and "blob" in files_of(pid))
    check("open with the proof -> 200", c.post("/api/items/%s/open" % pid).status_code == 200)
    # audit 7: one claim under _lock, even when many race
    _, br = encrypt()
    rid = create(c, br).json()["id"]
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(c.post("/api/items/%s/open" % rid).status_code)) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check("audit 7: 8 parallel opens -> exactly one 200, seven 410", sorted(codes) == [200] + [410] * 7, str(codes))
    check("audit 7: no meta temp files left", not any(".tmp" in n for d in os.listdir(DATA)
                                                       for n in (os.listdir(os.path.join(DATA, d)) if os.path.isdir(os.path.join(DATA, d)) else [])))
    # audit 9: per-IP limit on the public item routes (by Caddy's X-Forwarded-For, only with the proxy secret)
    abyss.IP_LIMIT = 3
    H9 = dict(PROXY, **{"X-Forwarded-For": "203.0.113.9"})
    got = [c.get("/api/items/" + "b" * 22, headers=H9).status_code for _ in range(4)]
    other = c.get("/api/items/" + "b" * 22, headers=dict(PROXY, **{"X-Forwarded-For": "203.0.113.10"})).status_code
    check("audit 9: 4th item request from one address in 10 min -> 429; another address still answered",
          got[:3] == [410, 410, 410] and got[3] == 429 and other == 410, str(got))
    abyss.IP_LIMIT = 100000
    abyss._ip_hits.clear()
    # audit 12: thumbnails no-store
    r = c.get("/api/library/thumb?root=photos&path=2026/trip/beach.jpg", headers={"X-Auth-Email": ADMIN})
    check("audit 12: library thumbnail Cache-Control no-store", r.status_code == 200 and r.headers.get("cache-control") == "no-store")
    # hold to play options
    check("part_seconds 3/5/10 kept, default 5; 4 -> 400",
          c.get("/api/items/" + create(c, encrypt()[1], part_seconds=3).json()["id"]).json().get("part_seconds") == 3
          and c.get("/api/items/" + create(c, encrypt()[1]).json()["id"]).json().get("part_seconds") == 5
          and create(c, encrypt()[1], part_seconds=4).status_code == 400)
    # forward-only album: /passed
    pk, pb, pparts = encrypt_album([("image", b"image/png", b"A" * 300)] * 3)
    pa = create(c, pb, parts=pparts).json()["id"]
    check("/passed before open -> 410", c.post("/api/items/%s/passed?part=0" % pa).status_code == 410)
    c.post("/api/items/%s/open" % pa)
    check("/passed without the proof -> 403", c.post("/api/items/%s/passed?part=0" % pa,
                                                     headers={"X-Abyss-Proof": wrong}).status_code == 403)
    check("/passed bad part -> 400", c.post("/api/items/%s/passed?part=3" % pa).status_code == 400)
    c.post("/api/items/%s/passed?part=0" % pa)
    c.post("/api/items/%s/passed?part=1" % pa)
    mpa = json.load(open(os.path.join(DATA, pa, "meta.json")))
    check("passed parts recorded, item not finished yet", mpa.get("parts_passed") == [0, 1] and not mpa.get("finished_at"))
    check("a passed part can't be fetched again (open -> 410)", c.post("/api/items/%s/open" % pa).status_code == 410)
    c.post("/api/items/%s/passed?part=2&done=1" % pa)
    mpa = json.load(open(os.path.join(DATA, pa, "meta.json")))
    na = [x for x in c.get("/api/items", headers={"X-Auth-Email": ADMIN}).json()["items"] if x["id"] == pa[:6]]
    check("last part done=1 -> finished quietly (no burn reason), notes say done with 3 passed",
          mpa.get("finished_at") and not mpa.get("burned_at") and na and na[0]["state"] == "done"
          and na[0]["parts_passed"] == 3 and not na[0]["burn_reasons"])
    check("a burn after the end changes nothing", c.post("/api/items/%s/burn?reason=blur" % pa).json().get("already") is True
          and not json.load(open(os.path.join(DATA, pa, "meta.json"))).get("burned_at"))
    # noVNC client served by Abyss itself
    r = c.get("/static/novnc/core/rfb.js")
    have_novnc = os.path.isdir(os.path.join(os.path.dirname(abyss.__file__), "novnc"))
    check("noVNC rfb.js served from the Abyss image (text/javascript) [needs the image's novnc copy]",
          (r.status_code == 200 and r.headers.get("content-type", "").startswith("text/javascript")) if have_novnc else True)
    check("noVNC route refuses traversal and non-js", c.get("/static/novnc/../app.py").status_code == 404
          and c.get("/static/novnc/core/x.txt").status_code == 404 and c.get("/static/novnc/app.py").status_code == 404)

    # ================= PIN (split key) =================
    abyss._pin_ip_hits.clear()
    WRONG_SALTLESS = "000000"
    logs = _sio.StringIO()
    al0 = open(alert_path).read()
    with contextlib.redirect_stdout(logs):
        P = encrypt_pin("123456")
        r = create(c, P["body"], pin=P["pin"])
    pj = r.json()
    poid = pj.get("id", "")
    check("PIN: create with a PIN -> 200", r.status_code == 200 and abyss.ID_RE.match(poid))
    pm = json.load(open(os.path.join(DATA, poid, "meta.json")))
    k2b64 = base64.urlsafe_b64encode(P["k2"]).decode().rstrip("=")
    check("PIN: meta stores K2, the verifier and the salt (never the PIN), tries 0",
          pm.get("pin", {}).get("k2") == k2b64 and pm["pin"].get("verifier") == pin_verifier("123456", P["salt"]).hex()
          and pm["pin"].get("salt") == P["salt"].hex() and pm["pin"].get("tries") == 0
          and "123456" not in json.dumps(pm) and pm.get("pin_wrapped") is False)
    check("PIN: meta.json is mode 600 (and the blob too)",
          stat.S_IMODE(os.stat(os.path.join(DATA, poid, "meta.json")).st_mode) == 0o600
          and stat.S_IMODE(os.stat(os.path.join(DATA, poid, "blob")).st_mode) == 0o600)
    with open(os.path.join(DATA, poid, "blob"), "rb") as f:
        pstored = f.read()
    check("PIN: the blob is the ciphertext only (K2 + verifier kept out of it)", pstored == P["ct"]
          and P["k2"] not in pstored)
    check("PIN: the create answer has no K2", k2b64 not in r.text and P["k2"].hex() not in r.text)
    pi = c.get("/api/items/" + poid).json()
    check("PIN: GET says pin + salt + KDF settings, nothing else (no K2, verifier, tries)",
          pi.get("pin") is True and pi.get("pin_salt") == P["salt"].hex() and pi.get("pin_iter") == 600000
          and k2b64 not in json.dumps(pi) and pm["pin"]["verifier"] not in json.dumps(pi) and "tries" not in json.dumps(pi))
    r = c.post("/api/items/%s/open" % poid)
    check("PIN: open without a PIN -> 403 pin-needed, not counted, not spent",
          r.status_code == 403 and r.json().get("state") == "pin-needed" and "blob" in files_of(poid)
          and json.load(open(os.path.join(DATA, poid, "meta.json")))["pin"]["tries"] == 0)
    wrong_ver = pin_verifier(WRONG_SALTLESS, P["salt"]).hex()
    seen_cd = []
    real_cd = abyss.hmac.compare_digest

    def spy_cd(a, b):
        seen_cd.append((a, b))
        return real_cd(a, b)
    abyss.hmac.compare_digest = spy_cd
    with contextlib.redirect_stdout(logs):
        r = c.post("/api/items/%s/open" % poid, json={"pin": wrong_ver})
    abyss.hmac.compare_digest = real_cd
    check("PIN: wrong PIN -> 403 bad-pin, 4 tries left; counted; the view NOT spent",
          r.status_code == 403 and r.json().get("state") == "bad-pin" and r.json().get("tries_left") == 4
          and "blob" in files_of(poid) and c.get("/api/items/" + poid).json().get("state") == "ready"
          and json.load(open(os.path.join(DATA, poid, "meta.json")))["pin"]["tries"] == 1)
    check("PIN: the verifier is compared with hmac.compare_digest (constant time)",
          (bytes.fromhex(wrong_ver), bytes.fromhex(pm["pin"]["verifier"])) in seen_cd)
    check("PIN: a wrong PIN answer carries no K2", k2b64 not in r.text)
    with contextlib.redirect_stdout(logs):
        r = c.post("/api/items/%s/open" % poid, json={"pin": pin_verifier("123456", P["salt"]).hex()})
    got = r.content
    check("PIN: right PIN -> 200: K2 first (32 bytes), then the ciphertext, in one answer",
          r.status_code == 200 and got[:32] == P["k2"] and got[32:] == P["ct"]
          and int(r.headers.get("content-length", 0)) == 32 + len(P["ct"]) and len(r.headers.get("x-view-code", "")) == 6)
    ck_ok = False
    with contextlib.suppress(Exception):
        ck_ok = AESGCM(split_key(P["k1"], got[:32])).decrypt(got[32:44], got[44:], None).endswith(PLAIN)
    check("PIN: HKDF(K1 || K2, 'abyss-content-v2') decrypts it", ck_ok)
    no_k1 = False
    try:
        AESGCM(P["k1"]).decrypt(got[32:44], got[44:], None)
    except Exception:
        no_k1 = True
    check("PIN: K1 alone (the link) does not decrypt it", no_k1)
    pm = json.load(open(os.path.join(DATA, poid, "meta.json")))
    check("PIN: K2 released once: gone from meta, ciphertext gone, second right PIN -> 410",
          "k2" not in pm["pin"] and "verifier" not in pm["pin"] and files_of(poid) == ["meta.json"]
          and c.post("/api/items/%s/open" % poid, json={"pin": pin_verifier("123456", P["salt"]).hex()}).status_code == 410)
    al1 = open(alert_path).read()[len(al0):]
    check("PIN: K2 never in the logs or the alert file", all(x not in logs.getvalue() + al1 for x in
                                                             (k2b64, P["k2"].hex()))
          and "123456" not in logs.getvalue() and "was opened" in al1)
    # five wrong PINs burn it
    abyss._pin_ip_hits.clear()
    B5 = encrypt_pin("4321")
    b5id = create(c, B5["body"], pin=B5["pin"], recipient="Five Tries").json()["id"]
    bad5 = pin_verifier("9999", B5["salt"]).hex()
    al1b = len(open(alert_path).read())
    left = [c.post("/api/items/%s/open" % b5id, json={"pin": bad5}).json().get("tries_left") for _ in range(4)]
    check("PIN: tries 1-4 -> 4, 3, 2, 1 left, still not spent", left == [4, 3, 2, 1] and "blob" in files_of(b5id), str(left))
    alw = open(alert_path).read()[al1b:]
    check("PIN alert: each wrong PIN writes one line with the count (1..4 of 5) and the 6-char id",
          [ln.split("got a wrong PIN (")[1].split(" tries")[0] for ln in alw.splitlines() if "got a wrong PIN" in ln]
          == ["1 of 5", "2 of 5", "3 of 5", "4 of 5"] and all(("item %s)" % b5id[:6]) in ln for ln in alw.splitlines())
          and b5id not in alw, alw)
    check("PIN alert: no PIN, verifier or salt in the wrong-PIN lines",
          all(x not in alw for x in ("9999", bad5, B5["salt"].hex())))
    al2 = len(open(alert_path).read())
    r = c.post("/api/items/%s/open" % b5id, json={"pin": bad5})
    m5b = json.load(open(os.path.join(DATA, b5id, "meta.json")))
    check("PIN: the 5th wrong PIN burns it: 410 'Too many wrong PINs', ciphertext + K2 gone, reason pin-tries",
          r.status_code == 410 and r.json().get("error") == "Too many wrong PINs" and r.json().get("state") == "pin-burned"
          and files_of(b5id) == ["meta.json"] and "k2" not in m5b["pin"] and m5b.get("burn_reasons") == ["pin-tries"])
    check("PIN: after the burn even the right PIN -> 410", c.post("/api/items/%s/open" % b5id,
          json={"pin": pin_verifier("4321", B5["salt"]).hex()}).status_code == 410)
    n5b = [x for x in c.get("/api/items", headers={"X-Auth-Email": ADMIN}).json()["items"] if x["id"] == b5id[:6]]
    check("PIN: the sender's note says burned before opening: pin-tries (5 tries), PIN item",
          n5b and n5b[0]["state"] == "burned" and n5b[0]["burn_reasons"] == ["pin-tries"] and n5b[0]["pin"] is True
          and n5b[0]["pin_tries"] == 5 and n5b[0]["burned_during_view"] is False)
    alb = open(alert_path).read()[al2:]
    check("PIN alert: the 5th wrong PIN writes 'burned after 5 wrong PINs' (no PIN value) and no wrong-PIN line",
          "burned after 5 wrong PINs (item %s)" % b5id[:6] in alb and "got a wrong PIN" not in alb
          and all(x not in alb for x in ("9999", bad5)), alb)
    # per-address limit (by Caddy's X-Forwarded-For) on top of the per-item 5
    abyss._pin_ip_hits.clear()
    abyss.PIN_IP_LIMIT = 2
    L = encrypt_pin("246810")
    lid2 = create(c, L["body"], pin=L["pin"]).json()["id"]
    HL = dict(PROXY, **{"X-Forwarded-For": "198.51.100.7"})
    bl = pin_verifier("111111", L["salt"]).hex()
    c.post("/api/items/%s/open" % lid2, json={"pin": bl}, headers=HL)
    c.post("/api/items/%s/open" % lid2, json={"pin": bl}, headers=HL)
    r = c.post("/api/items/%s/open" % lid2, json={"pin": pin_verifier("246810", L["salt"]).hex()}, headers=HL)
    check("PIN: per address: after 2 wrong PINs (limit 2) even the right one -> 429, not counted, not spent",
          r.status_code == 429 and r.json().get("state") == "pin-slow" and "blob" in files_of(lid2)
          and json.load(open(os.path.join(DATA, lid2, "meta.json")))["pin"]["tries"] == 2)
    r = c.post("/api/items/%s/open" % lid2, json={"pin": pin_verifier("246810", L["salt"]).hex()},
               headers=dict(PROXY, **{"X-Forwarded-For": "198.51.100.8"}))
    check("PIN: another address with the right PIN -> 200 (K2 + ciphertext)", r.status_code == 200
          and r.content[:32] == L["k2"] and r.content[32:] == L["ct"])
    abyss.PIN_IP_LIMIT = 10
    abyss._pin_ip_hits.clear()
    # bad input at create
    Q = encrypt_pin()
    check("PIN: bad salt / iterations -> 400", create(c, Q["body"], pin={"salt": "zz", "iter": 600000}).status_code == 400
          and create(c, Q["body"], pin={"salt": Q["salt"].hex(), "iter": 1000}).status_code == 400)
    before = set(os.listdir(DATA))
    check("PIN: a body too short for K2 + verifier -> 400, nothing kept",
          create(c, Q["body"][:70], pin=Q["pin"]).status_code == 400 and set(os.listdir(DATA)) == before)
    check("PIN: new passphrase items (pin_wrapped true) -> 400 'use a PIN'",
          create(c, encrypt()[1], pin_wrapped=True).status_code == 400)
    # old items still open: no PIN (K = K1, the whole suite above), and an old passphrase item
    ok_, ob = encrypt()
    oold = create(c, ob).json()["id"]
    mo = json.load(open(os.path.join(DATA, oold, "meta.json")))
    mo["pin_wrapped"] = True                          # made before the PIN batch: the key was wrapped in the link
    mo.pop("pin", None)
    abyss.write_meta(oold, mo)
    io_ = c.get("/api/items/" + oold).json()
    r = c.post("/api/items/%s/open" % oold)
    check("old passphrase item: info says pin_wrapped (no PIN), opens with its proof, no K2 prefix",
          io_.get("pin_wrapped") is True and io_.get("pin") is False and r.status_code == 200 and r.content == ob)
    old2 = create(c, encrypt()[1]).json()["id"]
    mo2 = json.load(open(os.path.join(DATA, old2, "meta.json")))
    for f_ in ("pin", "proof", "part_seconds", "stream"):
        mo2.pop(f_, None)                             # an item from before the audit batch
    abyss.write_meta(old2, mo2)
    check("an item from before the batch (no pin, no proof fields) still opens", c.post("/api/items/%s/open" % old2,
          headers={"X-Abyss-Proof": ""}).status_code == 200)

    # ================= Abyss Stream =================
    import websockets
    from websockets.sync.server import serve as ws_serve
    member_calls = []
    member = {"state": "idle"}
    ws_seen = []

    def ws_auth(conn, req):
        ws_seen.append(req.headers.get("Authorization", ""))
        if req.headers.get("Authorization") != "Basic " + __import__("base64").b64encode(b"rb:sesspw-xyz").decode():
            return conn.respond(401, "no")
        return None

    def ws_handler(conn):
        conn.send(b"RFB 003.008\n")
        for m in conn:
            conn.send(m)

    wsd = ws_serve(ws_handler, "127.0.0.1", 0, process_request=ws_auth, subprotocols=["binary"])
    threading.Thread(target=wsd.serve_forever, daemon=True).start()
    ws_port = wsd.socket.getsockname()[1]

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
            ok = self.headers.get("X-Rb-Secret") == os.environ["ABYSS_RB_SECRET"]
            member_calls.append(("GET", self.path, ok, None))
            self._out(200 if ok else 403, {"state": member["state"]} if ok else {})

        def do_POST(self):
            ok = self.headers.get("X-Rb-Secret") == os.environ["ABYSS_RB_SECRET"]
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            member_calls.append(("POST", self.path, ok, body))
            if self.path == "/start" and ok:
                member["state"] = "busy"
                return self._out(200, {"ws_user": "rb", "ws_pass": "sesspw-xyz", "ws_port": ws_port})
            if self.path == "/stop" and ok:
                member["state"] = "idle"
            self._out(200 if ok else 403, {"ok": ok})

    fm = HTTPServer(("127.0.0.1", 0), FakeMember)
    threading.Thread(target=fm.serve_forever, daemon=True).start()
    abyss.RB_API_PORT = fm.server_port
    abyss.rb_members = lambda: ["127.0.0.1"]
    MEMBER_PEER = ("10.251.31.7", 4000)
    mc = PC(abyss.app, client=MEMBER_PEER, origin="http://abyss:8300")
    ORIGIN = {"Origin": "https://abyss.example.test"}

    check("stream with a sound part -> 400", create(c, encrypt(mime=b"audio/mpeg")[1], stream=True, type="audio").status_code == 400)
    skey, sbody = encrypt(b"STREAM-PLAINTEXT-" * 50)
    sid = create(c, sbody, stream=True).json()["id"]
    check("stream item: info says stream", c.get("/api/items/" + sid).json().get("stream") is True)
    check("stream item: an outside browser's /open -> 403 'plays only as a stream', not spent",
          c.post("/api/items/%s/open" % sid).status_code == 403 and "blob" in files_of(sid))
    k64 = __import__("base64").urlsafe_b64encode(skey).decode().rstrip("=")
    member["state"] = "busy"
    r = c.post("/api/items/%s/stream" % sid, json={"k": k64, "w": 800, "h": 600})
    check("all members busy -> 503 'Try again in a minute', item untouched",
          r.status_code == 503 and "minute" in r.json().get("error", "") and "blob" in files_of(sid)
          and c.get("/api/items/" + sid).json().get("state") == "ready")
    member["state"] = "idle"
    check("/stream without the proof -> 403", c.post("/api/items/%s/stream" % sid, json={"k": k64},
                                                    headers={"X-Abyss-Proof": wrong}).status_code == 403)
    check("/stream with a bad key -> 400", c.post("/api/items/%s/stream" % sid, json={"k": "short"}).status_code == 400)
    logs = _sio.StringIO()
    with contextlib.redirect_stdout(logs):
        r = c.post("/api/items/%s/stream" % sid, json={"k": k64, "w": 5000, "h": 10})
    sc = r.headers.get("set-cookie", "")
    check("/stream -> 200 with ws path, 600 s cap and a view code", r.status_code == 200 and r.json().get("ws") == "/rb/ws"
          and r.json().get("cap") == 600 and len(r.json().get("view_code", "")) == 6)
    check("session cookie: abyss_rb, HttpOnly, SameSite=strict, Path=/rb/, 10 minutes, Secure (https site)",
          sc.startswith("abyss_rb=") and "HttpOnly" in sc and "samesite=strict" in sc.lower() and "Path=/rb/" in sc
          and "Max-Age=600" in sc and "Secure" in sc)
    cookie = sc.split(";")[0].split("=", 1)[1]
    st = [x for x in member_calls if x[1] == "/start"][-1]
    check("member got {id, key, rb} in the POST body with the secret; size clamped to 1280x320",
          st[2] and st[3]["id"] == sid and st[3]["key"] == k64 and len(st[3]["rb"]) >= 40
          and st[3]["w"] == 1280 and st[3]["h"] == 320)
    rbtok = st[3]["rb"]
    blob_all = b"".join(open(os.path.join(dp, f), "rb").read() for dp, _, fs in os.walk(DATA) for f in fs)
    check("the key is never in the logs, the item meta or /data", k64 not in logs.getvalue()
          and k64.encode() not in blob_all and rbtok.encode() not in blob_all and cookie.encode() not in blob_all)
    check("second /stream -> 410 (one view)", c.post("/api/items/%s/stream" % sid, json={"k": k64}).status_code == 410)
    check("outside info after the claim -> 410; outside /open -> 403",
          c.get("/api/items/" + sid).status_code == 410 and c.post("/api/items/%s/open" % sid).status_code == 403)
    check("member peer: /new, /api/library, /healthz-like admin routes refused",
          mc.get("/new", headers={"X-Auth-Email": ADMIN}).status_code == 403
          and mc.get("/api/library", headers={"X-Auth-Email": ADMIN}).status_code == 403
          and mc.post("/api/items/%s/stream" % sid, json={"k": k64}).status_code == 403)
    check("member: info with its rb token -> ready + view code; a wrong token -> 410",
          mc.get("/api/items/%s?rb=%s" % (sid, rbtok)).json().get("view_code") == r.json()["view_code"]
          and mc.get("/api/items/%s?rb=%s" % (sid, "x" * 43)).status_code == 410)
    check("the rb token from an outside peer is useless (403)",
          c.post("/api/items/%s/open?rb=%s" % (sid, rbtok)).status_code == 403)
    check("member: wrong rb token -> 403", mc.post("/api/items/%s/open?rb=%s" % (sid, "y" * 43)).status_code == 403)
    r2 = mc.post("/api/items/%s/open?rb=%s" % (sid, rbtok))
    check("member: right token + proof -> the ciphertext once", r2.status_code == 200 and r2.content == sbody)
    check("member: second fetch -> 410", mc.post("/api/items/%s/open?rb=%s" % (sid, rbtok)).status_code == 410)
    C = {"Cookie": "abyss_rb=" + cookie}
    check("/rb-auth (Caddy forward_auth): no cookie -> 401, valid unused cookie -> 200",
          c.get("/rb-auth").status_code == 401 and c.get("/rb-auth", headers=C).status_code == 200)
    from starlette.websockets import WebSocketDisconnect
    bad_origin = False
    try:
        with c.websocket_connect("/rb/ws", headers=dict(C, Origin="https://evil.example"), subprotocols=["binary"]) as w:
            w.receive_bytes()
    except WebSocketDisconnect:
        bad_origin = True
    check("websocket from another Origin -> refused (and the cookie is not used up)", bad_origin
          and c.get("/rb-auth", headers=C).status_code == 200)
    with c.websocket_connect("/rb/ws", headers=dict(C, **ORIGIN), subprotocols=["binary"]) as w:
        first = w.receive_bytes()
        w.send_bytes(b"pointer-event")
        echo = w.receive_bytes()
        used = c.get("/rb-auth", headers=C).status_code
    check("websocket bridged to the member's websockify with its Basic auth pair (bytes both ways)",
          first == b"RFB 003.008\n" and echo == b"pointer-event" and ws_seen and ws_seen[-1].startswith("Basic "))
    check("cookie is one-time: /rb-auth -> 401 once connected", used == 401)
    time.sleep(0.5)
    check("recipient disconnect -> member /stop called, session ended",
          any(x[1] == "/stop" and x[2] for x in member_calls) and json.load(open(os.path.join(DATA, sid, "meta.json"))).get("rb_ended"),
          str([x[:3] for x in member_calls]) + " " + str(json.load(open(os.path.join(DATA, sid, "meta.json"))).get("rb_ended")))
    again = False
    try:
        with c.websocket_connect("/rb/ws", headers=dict(C, **ORIGIN), subprotocols=["binary"]) as w:
            w.receive_bytes()
    except WebSocketDisconnect:
        again = True
    check("second websocket with the same cookie -> refused", again)
    refused = False
    try:
        with TestClient(abyss.app, client=("10.9.9.9", 5000)).websocket_connect("/rb/ws", headers=dict(C, **ORIGIN)) as w:
            w.receive_bytes()
    except WebSocketDisconnect:
        refused = True
    check("an unknown peer cannot open the websocket", refused)
    # a burn (any hint on the recipient's page) ends the session
    n_stop = sum(1 for x in member_calls if x[1] == "/stop")
    bkey, bbody = encrypt()
    bsid = create(c, bbody, stream=True).json()["id"]
    c.post("/api/items/%s/stream" % bsid, json={"k": __import__("base64").urlsafe_b64encode(bkey).decode().rstrip("=")})
    c.post("/api/items/%s/burn?reason=blur" % bsid)
    mb = json.load(open(os.path.join(DATA, bsid, "meta.json")))
    check("burn during a stream -> member /stop, ciphertext gone, reason kept",
          sum(1 for x in member_calls if x[1] == "/stop") == n_stop + 1 and mb.get("rb_ended") == "burn"
          and files_of(bsid) == ["meta.json"] and mb.get("burn_reasons") == ["blur"])
    # never connected within RB_CONNECT_WAIT -> the reaper ends it
    abyss.RB_CONNECT_WAIT = 0
    nkey, nbody = encrypt()
    nsid = create(c, nbody, stream=True).json()["id"]
    c.post("/api/items/%s/stream" % nsid, json={"k": __import__("base64").urlsafe_b64encode(nkey).decode().rstrip("=")})
    time.sleep(6.5)
    check("no websocket within the wait -> the reaper stops the member (no-connect)",
          json.load(open(os.path.join(DATA, nsid, "meta.json"))).get("rb_ended") == "no-connect")
    abyss.RB_CONNECT_WAIT = 60
    # PIN on a stream item: the PIN gates /stream; K2 goes only to the member (its /open), never to the recipient
    member["state"] = "idle"
    abyss._pin_ip_hits.clear()
    S = encrypt_pin("135790", plain=b"STREAM-PIN-PLAINTEXT-" * 40)
    spid = create(c, S["body"], pin=S["pin"], stream=True).json()["id"]
    sk1 = base64.urlsafe_b64encode(S["k1"]).decode().rstrip("=")
    sk2 = base64.urlsafe_b64encode(S["k2"]).decode().rstrip("=")
    n_start = sum(1 for x in member_calls if x[1] == "/start")
    r = c.post("/api/items/%s/stream" % spid, json={"k": sk1, "pin": pin_verifier("000000", S["salt"]).hex()})
    check("PIN stream: wrong PIN at /stream -> 403 bad-pin, no member started, not spent",
          r.status_code == 403 and r.json().get("state") == "bad-pin" and "blob" in files_of(spid)
          and sum(1 for x in member_calls if x[1] == "/start") == n_start
          and c.get("/api/items/" + spid).json().get("state") == "ready")
    check("PIN stream: no PIN at /stream -> 403 pin-needed", c.post("/api/items/%s/stream" % spid,
          json={"k": sk1}).json().get("state") == "pin-needed")
    logs2 = _sio.StringIO()
    with contextlib.redirect_stdout(logs2):
        r = c.post("/api/items/%s/stream" % spid, json={"k": sk1, "pin": pin_verifier("135790", S["salt"]).hex()})
    st = [x for x in member_calls if x[1] == "/start"][-1]
    check("PIN stream: right PIN -> 200 session; the recipient's answer has no K2",
          r.status_code == 200 and r.json().get("ws") == "/rb/ws" and sk2 not in r.text and S["k2"].hex() not in r.text)
    check("PIN stream: the member gets K1 in /start (no K2 on that wire)", st[3]["key"] == sk1 and sk2 not in json.dumps(st[3]))
    srb = st[3]["rb"]
    r2 = mc.post("/api/items/%s/open?rb=%s" % (spid, srb), headers={"X-Abyss-Proof": opener(S["k1"])})
    check("PIN stream: the member's /open -> K2 first, then the ciphertext (once)",
          r2.status_code == 200 and r2.content[:32] == S["k2"] and r2.content[32:] == S["ct"]
          and mc.post("/api/items/%s/open?rb=%s" % (spid, srb), headers={"X-Abyss-Proof": opener(S["k1"])}).status_code == 410)
    check("PIN stream: K2 gone from meta after the member fetch; never in the logs",
          "k2" not in json.load(open(os.path.join(DATA, spid, "meta.json")))["pin"] and sk2 not in logs2.getvalue())
    c.post("/api/items/%s/burn?reason=blur" % spid)             # ends the session (member /stop -> idle)
    abyss._pin_ip_hits.clear()
    # stream off without a secret
    old = abyss.RB_SECRET
    abyss.RB_SECRET = ""
    xid = create(c, encrypt()[1], stream=True).json()["id"]
    check("no ABYSS_RB_SECRET -> /stream 503 'not set up', item untouched",
          c.post("/api/items/%s/stream" % xid, json={"k": k64}).status_code == 503 and "blob" in files_of(xid))
    abyss.RB_SECRET = old
    check("no stray upload folders left behind", all(abyss.read_meta(n) for n in os.listdir(DATA)))

# ================= T1031 (2026-11-26): shared alert writer + /healthz detail =================
import album as _album                                    # noqa: E402
import ownerpin as _ownerpin                              # noqa: E402
_hs = TestClient(abyss.app, client=("10.9.9.9", 5000))
class _AdminPC(PC):
    """PC that sends the admin's X-Auth-Email on every request (PC then adds the proxy secret)."""
    def request(self, method, url, **kw):
        kw["headers"] = dict(kw.get("headers") or {}, **{"X-Auth-Email": ADMIN})
        return super().request(method, url, **kw)


_hc = _AdminPC(abyss.app)                                 # signed-in admin
check("T1031: an allowed peer (Caddy) without sign-in gets only {ok}", TestClient(abyss.app).get("/healthz").json()
      == {"ok": True})
check("T1031: 127.0.0.1 (Docker healthcheck) gets the detail",
      "alerts" in TestClient(abyss.app, client=("127.0.0.1", 5000)).get("/healthz").json())
r = _hc.get("/healthz")
j = r.json()
check("T1031: healthz 200 with detail for the signed-in admin", r.status_code == 200 and j.get("alerts", {}).get("ok") is True
      and j.get("data") is True and j.get("albums") is True and "find" in j, str(j))
check("T1031: other peers get only {ok}", _hs.get("/healthz").json() == {"ok": True})
_af = abyss.ALERT_FILE
if os.path.exists(_af):
    os.chmod(_af, 0o400)
os.chmod(ALERTS, 0o500)
r = _hc.get("/healthz")
check("T1031: alert path read-only -> 503, writable false", r.status_code == 503
      and r.json()["alerts"]["writable"] is False, str(r.json()))
check("T1031: stranger sees only {ok: false} while failing", _hs.get("/healthz").json() == {"ok": False})
check("T1031: a failed write returns False and is recorded",
      abyss.write_alert("x\n") is False and abyss.LAST_ALERT["err"] == "PermissionError")
os.chmod(ALERTS, 0o700)
if os.path.exists(_af):
    os.chmod(_af, 0o600)
check("T1031: path writable but last write failed -> still 503 (catches disk full)",
      _hc.get("/healthz").status_code == 503)
check("T1031: next good write clears it -> 200", abyss.write_alert("t1031 test line\n") is True
      and _hc.get("/healthz").status_code == 200)
abyss.LAST_ALERT.update(err_at=time.time() - 2 * abyss.ALERT_STALE_S, ok_at=0.0)
check("T1031: an old failure with the path writable again -> 200", _hc.get("/healthz").status_code == 200)
abyss.LAST_ALERT.update(err_at=0.0, err="")
_got = []
_real = abyss.write_alert
abyss.write_alert = lambda line, who="": _got.append((who, line)) or True
_ownerpin._alert("t1031 test")
_album._alert({"id": "a" * 22, "items": [{}]}, {"label": "x@example.test"}, "was tested")
abyss.write_alert = _real
check("T1031: album and owner-pin alerts go through the shared writer (email masked)",
      [w for w, _ in _got] == ["owner-pin", "album"] and "x@example.test" not in _got[1][1]
      and "[email]" in _got[1][1], str(_got))

fake.shutdown()
print("ALL PASS" if ok_all else "SOME FAILED", flush=True)
sys.exit(0 if ok_all else 1)
