"""Abyss: one-time, view-only media links (step 1-2 of ~/nuc-homelab/todo-code/ABYSS-PLAN.md), 2026-11-24.

Based on the retired MessageJay view-once app (~/nuc-homelab/messagejay/once/once.py). What carries over:
  * The file is encrypted in the SENDER'S browser (AES-256-GCM, a new random key each time). The key travels
    only in the link after "#", which browsers never send to a server. This server stores ciphertext it
    cannot open. (once.py's optional "key waits on the server" short-link mode is NOT carried over: Shlink
    makes the link short instead, so the key never touches this server.)
  * First open wins: the blob is renamed out of the way (os.rename is atomic) before a byte is sent, so a
    second open by anybody finds nothing (410).
  * Streamed with Cache-Control: no-store, then deleted. Unlike once.py, a broken download is NOT put back:
    the claim burns the item either way (once.py's put-back let a client read part, drop, and read again).
  * Unopened items are swept at expiry; the "opened" record (no key: the server never had one) stays 7 days.

    GET  /new                      send page (Jason only, via Caddy forward_auth)
    POST /api/items                encrypted upload (Jason only): 1 part, or an album of up to 20 parts back to back
    GET  /api/items                Jason's "opened" notes: his recent items, when opened, and every burn reason
                                   (same path as create, so the Caddy forward_auth that covers /api/items covers it)
    GET  /v/{id}                   viewer page (public; the id + #key is the credential)
    GET  /api/items/{id}           what the viewer may know before opening (type, view time, pin, label)
    POST /api/items/{id}/open      atomic claim -> ciphertext once; 410 after; 403 if secure_only w/o app
                                   (PIN items: JSON body {pin: verifier}; the answer starts with K2)
    POST /api/items/{id}/burn      the viewer saw a capture hint: burn now (later hints of the same view are added)
    GET  /api/library              step 5, admin: recent photos/videos in the read-only library mounts (search, roots)
    GET  /api/library/thumb        step 5, admin: a small JPEG of one library photo (made in memory, never stored)
    GET  /api/library/file         step 5, admin: one library file's bytes, for the BROWSER to encrypt like an upload
    GET  /api/library/find         step 3 "Find", admin: search the read-only sources by name, type, date (find.py)
    GET  /api/library/find/thumb   step 3, admin: a small JPEG of one found photo (made in memory, never stored)
    GET  /api/library/find/file    step 3, admin: one found file's bytes (photos, videos, sounds, PDFs only)
    GET  /api/library/find/zip     T1016, admin: several found files as one streamed .zip (src=&path= pairs)
    GET  /healthz                  any peer (Novashare's gateway table checks it over the docker network)
    POST /api/items/{id}/stream    Abyss Stream: claim + start a throwaway browser member, set the one-time cookie
    POST /api/items/{id}/passed    the viewer passed album part i (wiped); done=1 = the last one ended quietly
    GET  /rb-auth                  Caddy forward_auth for /rb/*: 200 while the stream cookie is valid and unused
    WS   /rb/ws                    the noVNC websocket, proxied to the member's websockify (cookie, once)
    GET  /static/novnc/...         the noVNC client (copied into THIS image from Alpine's novnc package)
    /album/*, /api/album/*         ALBUMS (album.py, 2026-11-24): Jason's editable, end-to-end encrypted albums (admin)
    GET  /a/{token}, /api/a/*      ALBUMS: a recipient's view of one album through one link (the URL is the access)
    /api/share/*                   SHAREABLE links (share.py, 2026-11-24): one item, many views until the end share
                                   date, Download, PIN, revoke (admin); recipients use the album routes /a/, /api/a/
    POST /api/trim/save            TRIMMER "Save to library" (trim.py, 2026-11-24, T0999): Jason's trimmed clip to the
                                   configured folder (admin). The trim itself is in the browser (static/trim.js)

ABYSS STREAM (2026-11-24, ~/nuc-homelab/abyss-rb): a "Stream only" item is never sent to the recipient. Abyss claims
it, hands {id, key, rb token} to a free abyss-rb member on the internal network (no internet), whose Chromium opens
http://abyss:8300/v/<id>?rb=<token>#k=<key> and shows it; the recipient gets only the VNC picture through /rb/ws.
The member's own requests come from ABYSS_RB_NET and may reach only the viewer routes (see gate()).

AUDIT FIXES (2026-11-24, same batch): open proof (meta.proof = sha256 of HKDF-SHA256(key, info "abyss-open"); /open,
/burn, /passed and /stream need the HKDF value, compared in constant time, so a cut-off key fails before the view is
spent and nobody without the key can burn an item); open_once under _lock; unique meta temp files; X-Auth-Email
trusted only with Caddy's X-Abyss-Proxy secret; per-IP limit on the public item routes (this Caddy has no rate-limit
module); HSTS; thumbnails no-store; Shlink without maxVisits (link previews used it up; the server enforces one view).

PIN (2026-11-24, replaces the 12-character passphrase for NEW items; old passphrase items still open until they
expire): the audit found that a short PIN wrapping the key IN the link can be guessed offline by anyone with the link.
Now the key is split. The link's #k= holds K1 (32 random bytes); the sender's browser makes K2 (32 random bytes) and
encrypts with HKDF-SHA256(K1 || K2, salt empty, info "abyss-content-v2"). K2 and the PIN verifier
PBKDF2-SHA256(PIN, 16-byte salt, 600 000) come to the server as the first 64 bytes of the upload BODY (not a header:
Caddy logs request headers on the create route) and are stored in meta.pin (meta files are mode 600). The server
never sees the PIN. To open, the viewer derives the verifier with the salt from GET /api/items/{id} and POSTs it in
the JSON body with the open proof; hmac.compare_digest. Right: K2 comes back as the first 32 bytes of the /open body,
in the same claim as the ciphertext, and is then deleted from meta. Wrong: counted; it never spends the view; the 5th
wrong try burns the item ("Too many wrong PINs", burn reason pin-tries). Wrong tries are also limited per address
(ABYSS_PIN_IP_LIMIT per hour), on top of the per-IP item limit. Stream items: /stream checks the PIN the same way, and
K2 reaches only the member that holds the session (its /open, rb token + abyss-rb network), never the recipient's
page. Items without a PIN are unchanged: the content key is K1 itself.
Why 6 digits is safe: with only the link you need K2, which the server releases only after a right PIN, 5 tries at
most (5 in 1 000 000); with only the server disk you lack K1.

STEP 5 (2026-11-24): "From library" on /new, the Novashare "Send as Abyss" handoff (postMessage, see send.js) and
the "opened" alert line (ABYSS_ALERT_FILE, mailed by the host's abyss_alert.py). The plaintext rule holds: the
library route only READS the library (mounted read-only) and hands the bytes to Jason's browser, which encrypts them
exactly like a picked file and uploads ciphertext through POST /api/items. Nothing plaintext is written to /data and
no upload path takes plaintext.

WHO MAY CREATE: X-Auth-Email, which only Caddy's forward_auth sets (the Caddy site must strip any inbound
copy). Trusted only from peers in ABYSS_ALLOWED_PEERS (default 127.0.0.1 + this container's default
gateway, which is how Caddy on the host reaches a port published on 127.0.0.1). The email must be in
ABYSS_ADMIN_EMAILS (comma list, from the environment; unset = nobody may create: fails closed).
"""
import asyncio
import base64
import contextlib
import errno
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import io
import ipaddress
import socket
import stat
import struct
import threading
import time

import httpx
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.requests import ClientDisconnect

import find                     # step 3 "Find" (2026-11-24): the read-only file index; off when ABYSS_FIND is unset

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
DATA = os.environ.get("ABYSS_DATA", "/data")
MAX_BYTES = int(os.environ.get("ABYSS_MAX_MB", "200")) * 1048576
PUBLIC_URL = os.environ.get("ABYSS_PUBLIC_URL", "").rstrip("/")
SHLINK_URL = os.environ.get("ABYSS_SHLINK_URL", "").rstrip("/")
SHLINK_KEY = os.environ.get("ABYSS_SHLINK_KEY", "").strip()
ADMINS = {e.strip().lower() for e in os.environ.get("ABYSS_ADMIN_EMAILS", "").split(",") if e.strip()}
# Step 4 (native viewers) pending: each paired app will hold a token; only its SHA-256 is kept here.
# Empty (today) = no app is paired, so every secure_only item is refused in a browser, as intended.
APP_TOKEN_HASHES = {h.strip().lower() for h in os.environ.get("ABYSS_APP_TOKEN_HASHES", "").split(",") if h.strip()}
PER_HOUR = int(os.environ.get("ABYSS_PER_HOUR", "30"))   # items one admin may create per hour; live keeps 30.
# 2026-11-24: env added so the browser suites can run back to back in one sandbox (test_viewer_pw's last section
# hit the 30 limit when it shared a sandbox with the other suites). Only sandbox compose files set it.
KEEP_RECORD = 7 * 86400
MAX_REASONS = 8                         # burn reasons kept per item (the first one is the cause)
REASON_WINDOW = 30                      # seconds after the burn in which more reasons of the same view are added
MINE_LIMIT = 50                         # items listed in Jason's notes
SWEEP_EVERY = int(os.environ.get("ABYSS_SWEEP_SECONDS", "60"))
SHLINK_TIMEOUT = 10.0
EXPIRY_HOURS = (1, 12, 24, 168)
VIEW_SECONDS = (10, 30, 60, 0)          # 0 = "full": the length of the video or sound
TYPES = ("image", "video", "audio", "document")
MAX_PARTS = 20                          # an album: up to 20 files in one item (step 3b)
PART_OVERHEAD = 28                      # per part: 12-byte iv + 16-byte GCM tag
ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")  # secrets.token_urlsafe(16): 128 bits
LABEL_RE = re.compile(r"^[^\x00-\x1f\x7f<>]{1,60}$")
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; media-src blob:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'")

# Step 5: the library picker. ABYSS_LIBRARY = "name=/path,name=/path" (read-only mounts; unset = no picker).
# Only these extensions are listed or served (browsers decode them: the viewer draws images with
# createImageBitmap and plays video from a blob: URL). HEIC is left out: Chrome cannot decode it.
LIB_IMAGE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif",
             ".webp": "image/webp"}
LIB_VIDEO = {".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}
LIB_MEDIA = {**LIB_IMAGE, **LIB_VIDEO}
LIB_MAX = int(os.environ.get("ABYSS_LIBRARY_MAX_MB", os.environ.get("ABYSS_MAX_MB", "200"))) * 1048576
LIB_TTL = int(os.environ.get("ABYSS_LIBRARY_TTL", "300"))      # seconds a file list is reused before a new walk
LIB_SCAN_CAP = 200000                                         # entries looked at per walk (a NAS share can be huge)
LIB_PAGE = 60                                                 # items per list answer (most recent first)
THUMB_PX = 320
THUMB_SRC_MAX = 60 * 1048576                                  # no thumbnail for a bigger photo (the tile shows its name)
ROOT_RE = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")
# Novashare's origin: the only page allowed to hand files to /new?from=novashare by postMessage.
HANDOFF_ORIGIN = os.environ.get("ABYSS_HANDOFF_ORIGIN", "https://drop.home.example.net").strip().rstrip("/")
# "Opened" alert: one line per open / first burn, appended here (a mounted folder; the host mails it). "" = off.
ALERT_FILE = os.environ.get("ABYSS_ALERT_FILE", "/alerts/abyss.alert").strip()
# /home's Abyss card (2026-11-24): counts only, rewritten by every sweep (every SWEEP_EVERY s). "" = off.
COUNTS_FILE = os.environ.get("ABYSS_COUNTS_FILE", "/alerts/abyss-counts.json").strip()
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+")
PROOF_RE = re.compile(r"^[0-9a-f]{64}$")
# Hold to play: how long each photo / PDF page shows before the next part (default 5). Jason 2026-11-24 (managed
# shares batch): also 30 s, 1, 2 and 5 min, and 0 = "until I lift my finger" (no timer: a second finger, or the mouse
# wheel, moves on; lifting still ends the view). 0 needs hold on (a view without a hold would never move on).
PART_SECONDS = (3, 5, 10, 30, 60, 120, 300, 0)
PART_SECONDS_TEXT = "part_seconds must be 3, 5, 10, 30, 60, 120, 300 or 0 (until the finger lifts; needs hold)"
# Caddy adds X-Abyss-Proxy: <secret> to every request it proxies here; X-Auth-Email is trusted only with it.
# Unset = nobody is admin (fails closed). Live: Proton Pass via ~/bin/dc + secrets.refs (also given to caddy-nuc).
PROXY_SECRET = os.environ.get("ABYSS_PROXY_SECRET", "").strip()
# Per-IP limit on the public item routes (Caddy v2.11.4 here has no rate_limit module: checked 2026-11-24).
IP_LIMIT = int(os.environ.get("ABYSS_IP_LIMIT", "120"))
IP_WINDOW = 600
GUEST_IP_LIMIT = int(os.environ.get("ABYSS_GUEST_IP_LIMIT", "20"))   # managed Guest links: per address per 10 min
MAX_VERSIONS = int(os.environ.get("ABYSS_MAX_VERSIONS", "50"))       # managed: versions kept per named item
HSTS = "max-age=31536000"
# Abyss Stream. RB_SECRET authenticates Abyss to its members (shared, >= 32 chars; unset = Stream off).
RB_SECRET = os.environ.get("ABYSS_RB_SECRET", "").strip()
RB_SERVICE = os.environ.get("ABYSS_RB_SERVICE", "abyss-rb")      # docker DNS: one A record per member (scale N)
RB_API_PORT = 8090
RB_CAP = int(os.environ.get("ABYSS_RB_CAP", "600"))              # 10 minutes per stream session
RB_CONNECT_WAIT = 60                                             # the recipient must connect within this
try:
    RB_NET = ipaddress.ip_network(os.environ["ABYSS_RB_NET"].strip()) if os.environ.get("ABYSS_RB_NET") else None
except ValueError:
    RB_NET = None
RB_COOKIE = "abyss_rb"
# The Origin a stream member's Chromium sends: it loads the viewer from the internal URL (supervisor ABYSS_URL).
RB_ORIGIN = os.environ.get("ABYSS_RB_ORIGIN", "http://abyss:8300").strip().rstrip("/")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")                       # 32 bytes, base64url without padding
# PIN (split key). The upload body of a PIN item starts with K2 (32) | verifier (32).
PIN_ITER = 600000
PIN_TRIES = 5                                                    # the 5th wrong PIN burns the item
PIN_HEAD = 64
PIN_IP_LIMIT = int(os.environ.get("ABYSS_PIN_IP_LIMIT", "10"))   # wrong PINs per address per hour (all items)
PIN_IP_WINDOW = 3600
SALT_RE = re.compile(r"^[0-9a-f]{32}$")


def _lib_roots() -> dict:
    """{name: real path} from ABYSS_LIBRARY. Bad names or relative paths are ignored (fails closed: no root)."""
    out = {}
    for pair in os.environ.get("ABYSS_LIBRARY", "").split(","):
        name, _, path = pair.strip().partition("=")
        name, path = name.strip().lower(), path.strip()
        if ROOT_RE.match(name) and path and os.path.isabs(path):
            out[name] = os.path.realpath(path)
    return out


LIB_ROOTS = _lib_roots()

_lock = threading.Lock()
_sent: dict = {}                         # email -> [times] for the hourly limit


def _default_gateway() -> str:
    """The container's default gateway from /proc/net/route ("" if none): Caddy on the host arrives from it."""
    try:
        with open("/proc/net/route") as f:
            for line in f.readlines()[1:]:
                p = line.split()
                if len(p) > 2 and p[1] == "00000000":
                    return socket.inet_ntoa(struct.pack("<L", int(p[2], 16)))
    except (OSError, ValueError):
        pass
    return ""


_peer_env = os.environ.get("ABYSS_ALLOWED_PEERS", "")
ALLOWED_PEERS = ({p.strip() for p in _peer_env.split(",") if p.strip()} if _peer_env
                 else {"127.0.0.1", _default_gateway()} - {""})


# ------------------------------------------------------------------ storage
def item_dir(oid: str) -> str:
    return os.path.join(DATA, oid)


def meta_path(oid: str) -> str:
    return os.path.join(item_dir(oid), "meta.json")


def blob_path(oid: str) -> str:
    return os.path.join(item_dir(oid), "blob")


def read_meta(oid: str):
    if not ID_RE.match(oid or ""):
        return None
    try:
        with open(meta_path(oid)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_meta(oid: str, m: dict) -> None:
    """Atomic: a reader sees the old meta or the new one, never half of one."""
    tmp = meta_path(oid) + ".tmp-" + secrets.token_hex(6)      # unique per writer (audit 7)
    # Mode 600 (PIN batch): a PIN item's meta holds K2 and the PIN verifier until it is opened.
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(m, f)
    os.replace(tmp, meta_path(oid))


def _unlink(p: str) -> None:
    with contextlib.suppress(OSError):
        os.remove(p)


def drop_blobs(oid: str) -> None:
    """Delete every ciphertext file of an item (the blob and any claimed or half-written copy)."""
    d = item_dir(oid)
    with contextlib.suppress(OSError):
        for n in os.listdir(d):
            if n == "blob" or n.startswith("blob."):
                _unlink(os.path.join(d, n))


def drop_item(oid: str) -> None:
    """Remove an item's folder. Only known file names inside a validated id's folder; no recursive delete."""
    if not ID_RE.match(oid):
        return
    drop_blobs(oid)
    with contextlib.suppress(OSError):
        for n in os.listdir(item_dir(oid)):
            if n == "meta.json" or n.startswith("meta.json.tmp"):
                _unlink(os.path.join(item_dir(oid), n))
    with contextlib.suppress(OSError):
        os.rmdir(item_dir(oid))


def sweep(now: float | None = None) -> dict:
    """Unopened past expiry: deleted. Opened/burned records past 7 days: deleted. Upload leftovers > 1 h: deleted."""
    now = time.time() if now is None else now
    out = {"expired": 0, "records": 0, "parts": 0}
    counts = {"waiting": 0, "opened_24h": 0, "burned_24h": 0}
    try:
        names = os.listdir(DATA)
    except OSError:
        return out
    for oid in names:
        if not ID_RE.match(oid):
            continue
        m = read_meta(oid)
        if m is None:                                   # a folder with no meta: an upload that died
            try:
                old = now - os.path.getmtime(item_dir(oid)) > 3600
            except OSError:
                old = False
            if old:
                drop_item(oid)
                out["parts"] += 1
            continue
        done = m.get("opened_at") or m.get("burned_at")
        counts["waiting"] += not done and now <= m.get("expires_at", 0)
        counts["opened_24h"] += bool(m.get("opened_at")) and now - m["opened_at"] <= 86400
        counts["burned_24h"] += bool(m.get("burned_at")) and now - m["burned_at"] <= 86400
        # T1033 B6 (2026-11-27): decide and drop under _lock, on a meta re-read inside it. Before, this ran with
        # no lock, so an open claiming the item at the same moment lost its claimed file or folder (500).
        with _lock:
            m = read_meta(oid)
            if m is None:                               # gone since the read above (an open does not remove meta)
                continue
            done = m.get("opened_at") or m.get("burned_at")
            if done and now - done > 3600:
                drop_blobs(oid)                         # a claim whose stream never ran: its ciphertext goes too
            if done and now - done > KEEP_RECORD:
                drop_item(oid)
                out["records"] += 1
            elif not done and now > m.get("expires_at", 0):
                drop_item(oid)
                out["expired"] += 1
    write_counts(counts)
    return out


def write_counts(counts: dict) -> None:
    """/home's Abyss card reads COUNTS_FILE: {"waiting", "opened_24h", "burned_24h", "at"}. Counts only: no id,
    recipient or time of any item. Whole-file swap (no half file is ever read). Never raises: a sweep must not fail."""
    if not COUNTS_FILE:
        return
    try:
        tmp = COUNTS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({**{k: int(v) for k, v in counts.items()}, "at": int(time.time())}, f)
        os.replace(tmp, COUNTS_FILE)
    except OSError as e:
        print("abyss counts not written:", type(e).__name__, flush=True)


async def _sweeper():
    while True:
        try:
            await asyncio.to_thread(sweep)
            await asyncio.to_thread(album.sweep)
            await asyncio.to_thread(pieces.sweep)       # T1084: piece uploads idle > 1 h
        except Exception as e:                          # keep sweeping; say why once per failure
            print("abyss sweep failed:", type(e).__name__, flush=True)
        await asyncio.sleep(SWEEP_EVERY)


@contextlib.asynccontextmanager
async def lifespan(_app):
    os.makedirs(DATA, mode=0o700, exist_ok=True)
    tasks = [asyncio.create_task(_sweeper()), asyncio.create_task(_rb_reaper())]
    find_stop = threading.Event()
    if find.SOURCES and os.environ.get("ABYSS_FIND_AUTO", "1") == "1":      # tests rebuild by hand (=0)
        threading.Thread(target=find.loop_forever, args=(find_stop,), daemon=True, name="abyss-find").start()
    try:
        yield
    finally:
        find_stop.set()
        for task in tasks:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="abyss", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


# ------------------------------------------------------------------ gate + headers
@app.middleware("http")
async def gate(request: Request, call_next):
    """Unknown peers refused (only Caddy and the healthcheck talk to us); cross-site POSTs refused; strict headers."""
    peer = request.client.host if request.client else ""
    path = request.url.path
    # Step 5: GET /healthz answers any peer (it only says {"ok": true|false}) so Novashare's gateway table can
    # check Abyss over the docker network (http://abyss:8300/healthz). Everything else stays peer-gated.
    open_health = request.method == "GET" and path == "/healthz"
    if rb_peer(peer):
        # An abyss-rb member's Chromium: only the viewer page, its script/style and the item routes it needs.
        if not RB_PATH_RE.match(path):
            return JSONResponse({"error": "not allowed from a stream member"}, status_code=403)
        # Audit 2026-11-24 #27: members get the same per-address limit as everyone, keyed by member address.
        if not ip_ok("rb:" + peer):
            return JSONResponse({"error": "Too many tries from this address. Wait a few minutes."}, status_code=429)
    elif peer not in ALLOWED_PEERS and not open_health:
        return JSONResponse({"error": "not allowed from this address"}, status_code=403)
    elif (PUBLIC_ITEM_RE.match(path) or ALBUM_PUBLIC_RE.match(path)) and not ip_ok(client_ip(request)):
        return JSONResponse({"error": "Too many tries from this address. Wait a few minutes."}, status_code=429)
    # Albums (2026-11-24): every /album and /api/album route is Jason's, checked HERE once for all of them (and again
    # in each handler). Only the app manifest and its icons are public (Chrome fetches them without the cookie).
    if ALBUM_ADMIN_RE.match(path) and not ALBUM_OPEN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can edit albums."}, status_code=403)
    # T1084 (2026-11-29): uploads in pieces (pieces.py) are Jason's too, checked here once (and per handler).
    if UP_ADMIN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can make Abyss links."}, status_code=403)
    # Shareable links (share.py, 2026-11-24): every /api/share route is Jason's, checked here once (and per handler).
    if SHARE_ADMIN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can make Abyss links."}, status_code=403)
    # Trimmer (trim.py, 2026-11-24): "Save to library" is Jason's only, checked here once (and in the handler).
    # Managed shares (managed.py, 2026-11-24): the /shares page and every /api/managed route are Jason's, checked
    # here once (and per handler). Caddy's @create matcher sends both through forward_auth + admin_only too.
    if MANAGED_ADMIN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can manage shares."}, status_code=403)
    if TRIM_ADMIN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can save to the library."}, status_code=403)
    if request.method == "POST" and (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":
        return JSONResponse({"error": "not allowed from another site"}, status_code=403)
    # Audit 2026-11-24 #8c: duckdns.org is a public suffix, so every *.home.example.net app (Jellyfin
    # included) is "same-site" and Sec-Fetch-Site alone lets a sibling POST with the SSO cookie. Every
    # state-changing request must carry Origin == this site exactly (browsers send Origin on every POST).
    if request.method not in ("GET", "HEAD", "OPTIONS") and not origin_ok(request.headers, rb_peer(peer)):
        return JSONResponse({"error": "not allowed from another site"}, status_code=403)
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["Strict-Transport-Security"] = HSTS
    resp.headers.setdefault("Cache-Control", "no-store")
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), display-capture=(), picture-in-picture=()"
    # Step 5: /new?from=novashare is opened by Novashare with window.open and talks back by postMessage. COOP
    # same-origin would cut that window off from its opener (window.opener = null), so only that page gets
    # unsafe-none. The viewer and everything else keep same-origin.
    handoff = request.url.path == "/new" and request.query_params.get("from") == "novashare"
    # Owner PIN (2026-11-24, ownerpin.py): /album/ and /shares no longer open the Novashare keyring popup, so they
    # keep same-origin like everything else.
    resp.headers["Cross-Origin-Opener-Policy"] = "unsafe-none" if handoff else "same-origin"
    return resp


RB_PATH_RE = re.compile(r"^/(v/[A-Za-z0-9_-]{22}|static/[a-z]+\.(js|css)|api/items/[A-Za-z0-9_-]{22}(/open|/burn|/passed)?"
                        r"|api/a/[A-Za-z0-9_-]{22}(/open|/burn|/passed|/item/[A-Za-z0-9_-]{22})?)$")
PUBLIC_ITEM_RE = re.compile(r"^/api/items/[A-Za-z0-9_-]{22}(/open|/burn|/passed|/stream)?$")
ALBUM_PUBLIC_RE = re.compile(r"^/(a/[^/]{1,64}|api/a/[^/]{1,64}(/.*)?)$")
ALBUM_ADMIN_RE = re.compile(r"^/(album|api/album)(/.*)?$")
SHARE_ADMIN_RE = re.compile(r"^/api/share(/.*)?$")
UP_ADMIN_RE = re.compile(r"^/api/up(/.*)?$")                     # T1084: pieces.py
TRIM_ADMIN_RE = re.compile(r"^/api/trim(/.*)?$")
MANAGED_ADMIN_RE = re.compile(r"^/(shares|api/managed)(/.*)?$")
ALBUM_OPEN_RE = re.compile(r"^/album/(manifest\.webmanifest|icon-(192|512)\.png)$")
_ip_hits: dict = {}


def rb_peer(peer: str) -> bool:
    """True for an address on the abyss-rb internal network (a stream member's Chromium)."""
    if not RB_NET or not peer:
        return False
    try:
        return ipaddress.ip_address(peer) in RB_NET
    except ValueError:
        return False


def origin_ok(headers, member: bool = False) -> bool:
    """Origin must equal this site: PUBLIC_URL when set, else the Host header (tests, sandbox). A stream member's
    Chromium (member=True) must send RB_ORIGIN. A missing Origin is refused (audit 2026-11-24 #8c)."""
    origin = (headers.get("origin") or "").rstrip("/")
    if not origin:
        return False
    if member:
        return bool(RB_ORIGIN) and origin == RB_ORIGIN
    if PUBLIC_URL:
        return origin == PUBLIC_URL
    host = headers.get("host") or ""
    return bool(host) and origin in ("http://" + host, "https://" + host)


def proxied(request) -> bool:
    """The request came through Caddy: it carries Caddy's X-Abyss-Proxy secret (constant-time compare)."""
    got = (request.headers.get("x-abyss-proxy") or "").strip()
    return bool(PROXY_SECRET and got and hmac.compare_digest(got.encode(), PROXY_SECRET.encode()))


def client_ip(request) -> str:
    """The visitor's address: Caddy's X-Forwarded-For (Caddy sets it to its remote address) only when the request
    carries the proxy secret; otherwise the TCP peer."""
    peer = request.client.host if request.client else ""
    if proxied(request):
        xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        return xff[:64] or peer
    return peer


def ip_ok(ip: str, limit: int | None = None) -> bool:
    """At most IP_LIMIT (or `limit`: Guest links use GUEST_IP_LIMIT under a "guest:" key) public item requests per
    address per 10 minutes (audit 9)."""
    now = time.time()
    with _lock:
        hits = [t for t in _ip_hits.get(ip, []) if now - t < IP_WINDOW]
        if len(hits) >= (IP_LIMIT if limit is None else limit):
            _ip_hits[ip] = hits
            return False
        hits.append(now)
        _ip_hits[ip] = hits
        if len(_ip_hits) > 5000:                                 # bounded: forget idle addresses
            for k in [k for k, v in _ip_hits.items() if not v or now - v[-1] > IP_WINDOW]:
                _ip_hits.pop(k, None)
    return True


def admin(request: Request) -> str:
    """The signed-in email if it is an Abyss admin, else "". X-Auth-Email counts only on a request that carries
    Caddy's proxy secret (audit 8), so a peer that reaches the port directly cannot claim to be Jason."""
    if not proxied(request):
        return ""
    email = (request.headers.get("x-auth-email") or "").strip().lower()
    return email if email and email in ADMINS else ""


def proof_ok(m: dict, request) -> bool:
    """Audit 3: the viewer proves it holds the item key. meta.proof = sha256(HKDF-SHA256(key, salt empty, info
    "abyss-open", 32 bytes)); the request sends the HKDF value (hex) in X-Abyss-Proof. Items made before this
    batch have no proof and are let through (they expire within 7 days)."""
    want = m.get("proof")
    if not want:
        return True
    got = (request.headers.get("x-abyss-proof") or "").strip().lower()
    if not PROOF_RE.match(got):
        return False
    return hmac.compare_digest(hashlib.sha256(bytes.fromhex(got)).hexdigest(), want)


_pin_ip_hits: dict = {}                  # address -> [times of wrong PINs] (all items)


def pin_ip_ok(ip: str) -> bool:
    """False once this address sent PIN_IP_LIMIT wrong PINs in the last hour (any items). Then even a right PIN
    waits: the try is refused with 429 and is NOT counted on the item.
    Audit 2026-11-24 #11: a True answer RESERVES one hit in the same locked step, so a parallel burst cannot pass
    the check many times before the wrong tries are counted. A wrong PIN keeps the reservation (that is its count);
    every other outcome gives it back with pin_ip_release()."""
    now = time.time()
    with _lock:
        hits = [t for t in _pin_ip_hits.get(ip, []) if now - t < PIN_IP_WINDOW]
        _pin_ip_hits[ip] = hits
        if len(_pin_ip_hits) > 5000:                             # bounded: forget idle addresses
            for k in [k for k, v in _pin_ip_hits.items() if not v or now - v[-1] > PIN_IP_WINDOW]:
                _pin_ip_hits.pop(k, None)
        if len(hits) >= PIN_IP_LIMIT:
            return False
        hits.append(now)
        return True


def pin_ip_release(ip: str) -> None:
    """Give back one reservation made by pin_ip_ok (the try was not a wrong PIN)."""
    with _lock:
        hits = _pin_ip_hits.get(ip)
        if hits:
            hits.pop()


def pin_match(m: dict, got: str) -> bool:
    """The viewer's PIN verifier (64 hex) against the stored one, constant time (hmac.compare_digest)."""
    want = str((m.get("pin") or {}).get("verifier") or "")
    if not (PROOF_RE.match(got or "") and PROOF_RE.match(want)):
        return False
    return hmac.compare_digest(bytes.fromhex(got), bytes.fromhex(want))


def forget_k2(m: dict) -> None:
    """Drop K2 and the verifier from a meta (after the one release, or when the item ends). Salt and tries stay."""
    if m.get("pin"):
        m["pin"].pop("k2", None)
        m["pin"].pop("verifier", None)


async def pin_of(request) -> str:
    """The PIN verifier from a small JSON body {"pin": "<64 hex>"} ("" when missing or malformed)."""
    try:
        if int(request.headers.get("content-length") or "0") > 4096 or not json_type(request):
            return ""
        j = await request.json()
    except (ValueError, TypeError):
        return ""
    v = str(j.get("pin") or "").lower() if isinstance(j, dict) else ""
    return v if PROOF_RE.match(v) else ""


def pin_wrong_locked(oid: str, m: dict, ip: str) -> bool:
    """With _lock held, after a wrong PIN: count it on the item and the address. The PIN_TRIES-th burns the item
    (ciphertext and K2 gone, reason pin-tries). Returns True when it burned."""
    p = m["pin"]
    p["tries"] = int(p.get("tries", 0)) + 1          # the address hit was reserved by pin_pre (audit #11)
    if p["tries"] >= PIN_TRIES:
        drop_blobs(oid)
        forget_k2(m)
        m.update({"burned_at": int(time.time()), "burn_reason": "pin-tries", "burn_reasons": ["pin-tries"],
                  "burned_during_view": False})
    write_meta(oid, m)
    return p["tries"] >= PIN_TRIES


def pin_refused(oid: str, m: dict, burned: bool) -> JSONResponse:
    """The answer to a wrong PIN (outside _lock: the alert writes a file). Every wrong PIN writes one alert line
    with the try count; the burning one writes "burned after 5 wrong PINs"."""
    if burned:
        print("abyss burn %s reason=pin-tries during_view=False" % oid[:6], flush=True)
        alert(m, "was burned before opening: burned after %d wrong PINs (item %s)" % (PIN_TRIES, oid[:6]))
        return err(410, "Too many wrong PINs", state="pin-burned")
    # 2026-11-24: one alert line per wrong PIN too (the try count only, never the PIN or its verifier), so Jason's
    # email shows someone guessing before the 5th try burns it. Tested in test_abyss.py ("PIN alert").
    alert(m, "got a wrong PIN (%d of %d tries, item %s)" % (m["pin"]["tries"], PIN_TRIES, oid[:6]))
    return err(403, "That PIN doesn't match.", state="bad-pin", tries_left=PIN_TRIES - m["pin"]["tries"])


def pin_pre(request, got: str):
    """Before a PIN item's try: the address limit, then a well-formed verifier. Neither is counted on the item."""
    ip = client_ip(request)
    if not pin_ip_ok(ip):
        return ip, err(429, "Too many wrong PINs from this address. Wait an hour.", state="pin-slow")
    if not got:
        pin_ip_release(ip)
        return ip, err(403, "This one needs its PIN.", state="pin-needed")
    return ip, None


def json_type(request) -> bool:
    """The body is declared application/json (audit 2026-11-24 #8c: no text/plain "simple" request body)."""
    return (request.headers.get("content-type") or "").split(";")[0].strip().lower() == "application/json"


def err(code: int, msg: str, **extra) -> JSONResponse:
    return JSONResponse({"error": msg, **extra}, status_code=code)


# T1033 B5 (2026-11-27 autopilot): before, both upload loops answered EVERY failure with 400 "stopped part way" and
# logged nothing, so a full NUC disk looked like a phone dropping off. Now a disconnect stays a quiet 400, a full
# disk is a logged 507 + alert line, any other disk error a logged 503 (retry later). Checked by the T1033 B5 checks
# in test_abyss.py (ENOSPC on the write -> 507 and the half-written item is dropped) and test_album.py.
UPLOAD_NO_SPACE = (errno.ENOSPC, errno.EDQUOT)


def upload_failed(e: BaseException, where: str) -> JSONResponse:
    """The answer for an upload body that could not be saved. `where` is "item" or "album" (log text only).

    The caller has already removed its partial file. Logs the exception type and errno only, never paths or bodies."""
    if isinstance(e, ClientDisconnect):
        return err(400, "The upload stopped part way. Try again.")
    if isinstance(e, OSError):
        print("abyss upload %s disk error: %s errno=%s" % (where, type(e).__name__, e.errno), flush=True)
        if e.errno in UPLOAD_NO_SPACE:
            write_alert("abyss upload refused (%s): the disk is full\n" % where)
            return err(507, "Abyss is out of space right now. Try again later.")
        r = err(503, "Abyss could not save the upload. Try again in a minute.")
        r.headers["Retry-After"] = "60"
        return r
    print("abyss upload %s failed: %s" % (where, type(e).__name__), flush=True)
    return err(400, "The upload stopped part way. Try again.")


# T1031 (2026-11-26 autopilot): ONE alert writer for app.py, album.py and ownerpin.py. Before, each had its own copy
# that only printed on OSError, so a read-only or full alert folder lost every "opened"/"burned" line in silence and
# /healthz still said ok. LAST_ALERT keeps the last good and last failed write; /healthz turns a failure into 503.
LAST_ALERT = {"ok_at": 0.0, "err_at": 0.0, "err": ""}
ALERT_STALE_S = 3600          # a failed write older than this (with the path writable again) stops failing /healthz


def write_alert(line: str, who: str = "") -> bool:
    """Append one alert line to ALERT_FILE and record the result in LAST_ALERT. Never raises; False when not written.
    `who` only names the caller in the log line ("album", "owner-pin"), as the three old copies did."""
    if not ALERT_FILE:
        return False
    try:
        fd = os.open(ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode("utf-8", "replace"))
        finally:
            os.close(fd)
    except OSError as e:
        LAST_ALERT.update(err_at=time.time(), err=type(e).__name__)
        print("abyss %salert not written:" % (who + " " if who else ""), type(e).__name__, flush=True)
        return False
    LAST_ALERT["ok_at"] = time.time()
    return True


def alerts_health() -> dict:
    """Alert path state for /healthz. writable = the file (or its folder, before the first alert makes the file) is
    writable now; ok is False when it is not, or when the last write failed under ALERT_STALE_S ago with no good
    write after it (catches a full disk, which os.access cannot see). No ALERT_FILE set = alerts off = ok."""
    if not ALERT_FILE:
        return {"ok": True, "configured": False}
    if os.path.exists(ALERT_FILE):
        writable = os.access(ALERT_FILE, os.W_OK)
    else:
        writable = os.access(os.path.dirname(ALERT_FILE) or ".", os.W_OK)
    a = LAST_ALERT
    recent_fail = a["err_at"] > a["ok_at"] and time.time() - a["err_at"] < ALERT_STALE_S
    return {"ok": writable and not recent_fail, "configured": True, "writable": writable,
            "last_ok_at": int(a["ok_at"]) or None, "last_err_at": int(a["err_at"]) or None, "last_err": a["err"] or None}


def alert(m: dict, what: str) -> None:
    """Step 5: one "opened"/"burned" line for Jason, appended to ALERT_FILE (the host's abyss_alert.py mails it).
    The id is cut to 6 characters (the full id is half a link credential); an email typed as the recipient label
    is masked, so no address lands in the note. Never raises: an alert must not break an open or a burn."""
    if not ALERT_FILE:
        return
    label = EMAIL_RE.sub("[email]", str(m.get("recipient", "")))[:60]
    n = len(m.get("parts") or [1])
    thing = ("album of %d" % n) if n > 1 else {"image": "photo", "video": "video", "audio": "sound",
                                                "document": "document"}.get(m.get("type"), "item")
    line = "%s abyss: %s for %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), thing, label, what)
    write_alert(line)


# ------------------------------------------------------------------ pages
@app.get("/healthz")
async def healthz(request: Request):
    """ok = data folder writable AND alerts writable (T1031) AND albums folder writable. Everyone gets {ok} (the gate
    lets Novashare's gateway table read it); only 127.0.0.1 (Docker healthcheck, docker exec) and a signed-in admin
    also get the detail and Find's state (info only, never fails the check). T1031 (2026-11-26): before, only DATA
    was checked, so lost alerts never showed. First try gave the detail to ALLOWED_PEERS: WRONG, Caddy is one, so
    the public URL showed it (seen live); fixed by t1031b_patch.py."""
    data_ok = os.path.isdir(DATA) and os.access(DATA, os.W_OK)
    al = alerts_health()
    albums = os.path.join(DATA, "albums")      # album.py makes it on first use: a missing folder is fine if DATA is
    albums_ok = os.access(albums, os.W_OK) if os.path.isdir(albums) else data_ok
    ok = data_ok and al["ok"] and albums_ok
    body = {"ok": ok}
    peer = request.client.host if request.client else ""
    if peer == "127.0.0.1" or admin(request):
        st = dict(find._status)
        body.update(data=data_ok, albums=albums_ok, alerts=al,
                    find={"on": bool(find.SOURCES), "building": st.get("building"),
                          "built_at": int(st.get("built_at") or 0) or None, "error": st.get("error") or None})
    return JSONResponse(body, status_code=200 if ok else 503)


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


@app.get("/new")
async def new_page(request: Request):
    if not admin(request):
        return err(403, "Only Jason can make Abyss links.")
    # Step 5: send.js learns Novashare's origin (for the postMessage handoff) from a <meta> filled in here: the CSP
    # forbids inline script. The origin comes from the environment only, and only a plain scheme://host[:port].
    page = await asyncio.to_thread(_read_text, os.path.join(STATIC, "send.html"))   # ruff ASYNC230 (audit)
    safe = HANDOFF_ORIGIN if re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", HANDOFF_ORIGIN) else ""
    return HTMLResponse(page.replace("@@HANDOFF_ORIGIN@@", safe))


@app.get("/v/{oid}")
async def view_page(oid: str):
    # The page holds nothing; it is the same for every id (the id is only read by its script). A live album stream
    # alias (album.py) gets the album viewer instead: the stream member opens /v/<alias> like any stream item.
    if album.is_alias(oid):
        return FileResponse(os.path.join(STATIC, "aview.html"), media_type="text/html; charset=utf-8")
    return FileResponse(os.path.join(STATIC, "view.html"), media_type="text/html; charset=utf-8")


@app.get("/static/{name}")
async def static(name: str):
    types = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
    ext = os.path.splitext(name)[1]
    if not re.match(r"^[a-z]+\.(js|css)$", name) or not os.path.isfile(os.path.join(STATIC, name)):
        return err(404, "not found")
    return FileResponse(os.path.join(STATIC, name), media_type=types[ext])


NOVNC = os.path.join(HERE, "novnc")
NOVNC_RE = re.compile(r"^(core|vendor)(/[A-Za-z0-9_.-]+){1,6}\.js$")


@app.get("/static/novnc/{rest:path}")
async def novnc(rest: str):
    """The noVNC client for the Stream wrapper. Served by Abyss from its own image (copied from Alpine's novnc
    package at build), never by a member: a member must never be able to put script on this origin."""
    if not NOVNC_RE.match(rest) or ".." in rest.split("/"):
        return err(404, "not found")
    full = os.path.join(NOVNC, *rest.split("/"))
    if not os.path.isfile(full):
        return err(404, "not found")
    return FileResponse(full, media_type="text/javascript; charset=utf-8")


# ------------------------------------------------------------------ create
def _parse_meta(raw: str):
    """The item settings from the X-Abyss-Meta header (JSON). Returns (dict, "") or (None, reason)."""
    try:
        j = json.loads(raw or "")
        assert isinstance(j, dict)
    except (ValueError, AssertionError):
        return None, "bad meta"
    typ = j.get("type")
    hours = j.get("expiry_hours")
    view = j.get("view_seconds")
    view = 0 if view == "full" else view
    label = str(j.get("recipient") or "").strip()
    if typ not in TYPES:
        return None, "type must be image, video, audio or document"
    if hours not in EXPIRY_HOURS or isinstance(hours, bool):
        return None, "expiry_hours must be 1, 12, 24 or 168"
    if view not in VIEW_SECONDS or isinstance(view, bool):
        return None, "view_seconds must be 10, 30, 60 or full"
    if not LABEL_RE.match(label):
        return None, "recipient label: 1-60 characters, no < or >"
    # Album (step 3b): parts = [{type, size}], one per file, in upload order; each part is iv(12) | ciphertext+tag
    # under the same item key with its own iv (and "abyss:<i>/<n>" as AES-GCM additional data, so parts cannot be
    # reordered or dropped). Without parts (a pre-3b sender) the whole body is one part and has no additional data.
    parts = j.get("parts")
    if parts is not None:
        if not isinstance(parts, list) or not 1 <= len(parts) <= MAX_PARTS:
            return None, "parts: 1 to %d files" % MAX_PARTS
        clean = []
        for p in parts:
            if not isinstance(p, dict) or p.get("type") not in TYPES:
                return None, "each part needs a type: image, video, audio or document"
            n = p.get("size")
            if not isinstance(n, int) or isinstance(n, bool) or n < PART_OVERHEAD + 1:
                return None, "each part needs its size in bytes"
            clean.append({"type": p["type"], "size": n})
        parts = clean
        if sum(p["size"] for p in parts) > MAX_BYTES + PART_OVERHEAD * len(parts):
            return None, "Too big: %d MB at most in all." % (MAX_BYTES // 1048576)
    for k, default in (("pin_wrapped", False), ("secure_only", False), ("hold", True), ("stream", False)):
        if not isinstance(j.get(k, default), bool):
            return None, k + " must be true or false"
    part_secs = j.get("part_seconds", 5)
    if part_secs not in PART_SECONDS or isinstance(part_secs, bool) or (part_secs == 0 and not j.get("hold", True)):
        return None, PART_SECONDS_TEXT
    proof = str(j.get("proof") or "").lower()
    if not PROOF_RE.match(proof):                                # audit 3: every new item carries its open proof
        return None, "proof: 64 hex characters"
    if j.get("pin_wrapped"):                # the PIN batch: no NEW passphrase items (old ones still open)
        return None, "Passphrase links are retired: use a PIN."
    pin = j.get("pin")
    if pin is not None:                     # {salt: 32 hex, iter: 600000}; K2 + verifier come in the body
        it = pin.get("iter") if isinstance(pin, dict) else None
        if not isinstance(pin, dict) or not SALT_RE.match(str(pin.get("salt") or "")) or it != PIN_ITER \
                or isinstance(it, bool):
            return None, "pin: {salt: 32 hex characters, iter: %d}" % PIN_ITER
        pin = {"salt": pin["salt"], "iter": PIN_ITER, "tries": 0}
    stream = j.get("stream", False)
    if stream and any(p["type"] not in ("image", "video") for p in (parts or [{"type": typ}])):
        return None, "Stream only works for photos and videos."
    # hold (step 3b, default on): the viewer shows the media only while a finger or mouse button is held on it.
    return {"type": typ, "expiry_hours": hours, "view_seconds": view, "recipient": label,
            # Step 5 (2026-11-24): the native apps were cancelled (Jason: web page only), so a NEW item can never be
            # app-only: secure_only is ignored and stored as false. Old items that have it are still refused in a
            # browser by open_once (they stay unopenable, as they were made).
            "pin_wrapped": False, "pin": pin, "secure_only": False,
            "hold": j.get("hold", True), "parts": parts, "aad": parts is not None, "max_views": 1,
            "stream": stream, "part_seconds": part_secs, "proof": proof}, ""


async def shlink_short(long_url: str, expires_at: float):
    """A one-visit Shlink short URL for long_url, or (None, note). Never raises."""
    if not (SHLINK_URL and SHLINK_KEY):
        return None, "shlink not configured"
    # No maxVisits (audit 5): link previews (chat apps fetch links) used up the one visit. Abyss enforces one view.
    body = {"longUrl": long_url, "findIfExists": False, "tags": ["abyss"],
            "validUntil": dt.datetime.fromtimestamp(expires_at, dt.timezone.utc).isoformat(timespec="seconds")}
    try:
        async with httpx.AsyncClient(timeout=SHLINK_TIMEOUT) as c:
            r = await c.post(SHLINK_URL + "/rest/v3/short-urls", json=body, headers={"X-Api-Key": SHLINK_KEY})
        short = r.json().get("shortUrl") if r.status_code in (200, 201) else None
        return (short, "") if short else (None, "shlink answered %d" % r.status_code)
    except (httpx.HTTPError, ValueError, AttributeError) as e:
        return None, "shlink unreachable (%s)" % type(e).__name__


@app.post("/api/items")
async def create(request: Request):
    me = admin(request)
    if not me:
        return err(403, "Only Jason can make Abyss links.")
    meta, why = _parse_meta(request.headers.get("x-abyss-meta", ""))
    if not meta:
        return err(400, why)
    try:
        declared = int(request.headers.get("content-length") or "0")
    except ValueError:
        return err(400, "bad Content-Length")
    limit = MAX_BYTES + PART_OVERHEAD * len(meta["parts"] or [0])
    head_need = PIN_HEAD if meta["pin"] else 0            # a PIN item's body starts with K2 (32) | verifier (32)
    if declared and declared > limit + head_need:
        return err(413, "Too big: %d MB at most." % (MAX_BYTES // 1048576))
    now = time.time()
    refused = rate_ok(me, now)
    if refused:
        return refused
    oid = secrets.token_urlsafe(16)
    while os.path.exists(item_dir(oid)):
        oid = secrets.token_urlsafe(16)
    os.makedirs(item_dir(oid), mode=0o700)
    part = blob_path(oid) + ".part"
    size = 0
    head = b""
    try:
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            async for chunk in request.stream():
                if len(head) < head_need:                   # kept in memory, never in the blob file
                    take = head_need - len(head)
                    head, chunk = head + chunk[:take], chunk[take:]
                    if not chunk:
                        continue
                size += len(chunk)
                if size > limit:                            # 12-byte iv + 16-byte tag per part
                    raise OverflowError
                f.write(chunk)
    except OverflowError:
        drop_item(oid)
        return err(413, "Too big: %d MB at most." % (MAX_BYTES // 1048576))
    except Exception as e:                                  # T1033 B5: disconnect 400, disk full 507, disk 503
        drop_item(oid)
        return upload_failed(e, "item")
    return await finish_item(request, me, meta, oid, part, size, head, now)


def rate_ok(me: str, now: float):
    """The hourly create limit (PER_HOUR per admin). None = allowed (and counted), else the 429 answer.

    T1084 (2026-11-29 autopilot): moved out of create() unchanged so pieces.start counts an upload once, at its
    start, and never again per piece. test_abyss.py's limit checks still pass on the moved code."""
    with _lock:
        times = [t for t in _sent.get(me, []) if now - t < 3600]
        if len(times) >= PER_HOUR:
            _sent[me] = times
            return err(429, "That's %d in one hour. Try again later." % PER_HOUR)
        times.append(now)
        _sent[me] = times
    return None


async def finish_item(request: Request, me: str, meta: dict, oid: str, part: str, size: int, head: bytes,
                      now: float):
    """Turn a fully received ciphertext file into a live item: the one shared tail of both upload doors.

    `part` is the ciphertext (without the PIN head) at any path on the DATA disk; `size` its length; `head` the
    first PIN_HEAD body bytes of a PIN item (K2 | verifier), b"" otherwise; item_dir(oid) must exist.
    Returns the sender's JSON dict, or an error JSONResponse after removing the item folder AND `part`.
    T1084 (2026-11-29 autopilot): moved out of create() word for word, so POST /api/items and the piece door
    (pieces.py finish) run the same empty / PIN-head / parts-sum checks; before, only create() had them."""
    head_need = PIN_HEAD if meta["pin"] else 0

    def refuse(code: int, msg: str) -> JSONResponse:
        drop_item(oid)
        _unlink(part)                                       # a piece upload's file lives outside the item folder
        return err(code, msg)

    if size < PART_OVERHEAD + 1:                            # iv + tag + at least one byte
        return refuse(400, "empty upload")
    if head_need:
        if len(head) != PIN_HEAD or head[:32] == bytes(32):
            return refuse(400, "The PIN part of the upload is missing. Try again.")
        meta["pin"].update({"k2": base64.urlsafe_b64encode(head[:32]).decode().rstrip("="),
                            "verifier": head[32:].hex()})
        head = b""
    if meta["parts"] is None:
        meta["parts"] = [{"type": meta["type"], "size": size}]
    elif size != sum(p["size"] for p in meta["parts"]):     # all parts or none: a short or long body is refused
        return refuse(400, "The upload doesn't match its parts. Try again.")
    meta["type"] = meta["parts"][0]["type"]
    os.replace(part, blob_path(oid))
    expires_at = now + meta["expiry_hours"] * 3600
    meta.update({"size": size, "created_at": int(now), "expires_at": int(expires_at), "by": me})
    write_meta(oid, meta)
    long_url = (PUBLIC_URL or str(request.base_url).rstrip("/")) + "/v/" + oid
    short, note = await shlink_short(long_url, expires_at)
    out = {"id": oid, "link": short or long_url, "long_url": long_url, "short": bool(short),
           "expires_at": int(expires_at)}
    if note and SHLINK_URL:
        out["note"] = note
    return out


# ------------------------------------------------------------------ view
def _app_ok(request: Request) -> bool:
    tok = (request.headers.get("x-abyss-app-token") or "").strip()
    if not tok or not APP_TOKEN_HASHES:
        return False
    h = hashlib.sha256(tok.encode()).hexdigest()
    return any(hmac.compare_digest(h, w) for w in APP_TOKEN_HASHES)


def rb_token_ok(m: dict, request) -> bool:
    """A stream member's request: from the abyss-rb network AND with the session's rb token (?rb=, hash compared)."""
    peer = request.client.host if request.client else ""
    tok = (request.query_params.get("rb") or "").strip()
    want = m.get("rb_hash") or ""
    if not (rb_peer(peer) and tok and want and len(tok) < 100):
        return False
    return hmac.compare_digest(hashlib.sha256(tok.encode()).hexdigest(), want)


def _info(m: dict) -> dict:
    out = {"state": "ready", "type": m["type"], "view_seconds": m["view_seconds"], "recipient": m["recipient"],
           "pin_wrapped": m["pin_wrapped"], "secure_only": m["secure_only"], "hold": m.get("hold", True),
           "size": m["size"], "parts": m.get("parts") or [{"type": m["type"], "size": m["size"]}],
           "aad": bool(m.get("aad")), "stream": bool(m.get("stream")), "part_seconds": m.get("part_seconds", 5),
           "pin": bool(m.get("pin"))}
    if m.get("pin"):                    # only the salt and the KDF settings: never K2, the verifier or the tries
        out.update({"pin_salt": m["pin"]["salt"], "pin_iter": m["pin"]["iter"]})
    return out


@app.get("/api/items/{oid}")
async def info(oid: str, request: Request):
    """Before opening: only what the viewer needs to ask for a PIN (salt + KDF settings) and say how it plays. A stream member
    (rb token) gets the same answer for its claimed item until its session ends."""
    m = read_meta(oid)
    if m and m.get("stream") and rb_token_ok(m, request) and not m.get("burned_at") and not m.get("rb_ended"):
        out = _info(m)
        out["view_code"] = m.get("view_code", "")
        return out
    if not m or m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
        return err(410, "gone", state="gone")
    return _info(m)


@app.post("/api/items/{oid}/open")
async def open_once(oid: str, request: Request):
    m = read_meta(oid)
    if not m:
        return err(410, "gone", state="gone")
    if m.get("stream"):
        return _open_member(oid, m, request)
    if m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
        return err(410, "gone", state="gone")
    if m.get("secure_only") and not _app_ok(request):
        return err(403, "open in the Abyss app", state="secure-only")
    if not proof_ok(m, request):                    # a cut-off or wrong key: refused BEFORE the view is spent
        return err(403, "The key doesn't match.", state="bad-key")
    got, ip = "", ""
    if m.get("pin"):                                # PIN items: the verifier, checked in the same lock as the claim
        got = await pin_of(request)
        ip, bad = pin_pre(request, got)
        if bad:
            return bad
    # ONCE: whoever renames it first has it; everybody after finds nothing. Under _lock (audit 7) so the claim and
    # its meta write are one step against a parallel burn. A PIN item's PIN check, K2 release and claim are this
    # same step: a wrong PIN changes only the try count and never spends the view.
    claimed = blob_path(oid) + ".open-" + secrets.token_hex(6)
    k2 = b""
    wrong = False
    try:
        with _lock:
            m = read_meta(oid) or m
            # T1033 B6: expiry re-checked inside the lock too, so the open and the sweep agree on "expired".
            if m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
                return err(410, "gone", state="gone")
            wrong = bool(m.get("pin")) and not pin_match(m, got)
            if wrong:
                burned = pin_wrong_locked(oid, m, ip)
            else:
                try:
                    os.rename(blob_path(oid), claimed)
                except OSError:
                    return err(410, "gone", state="gone")
                if m.get("pin"):
                    k2 = _unb64u(m["pin"].get("k2") or "")
                    forget_k2(m)                    # released once: it is no longer on the disk
                view_id = secrets.token_urlsafe(16)
                m["opened_at"] = int(time.time())
                m["view_id"] = view_id
                m["view_code"] = view_id[:6]
                write_meta(oid, m)
    finally:
        if ip and not wrong:                        # audit #11: only a wrong PIN keeps its address reservation
            pin_ip_release(ip)
    if wrong:
        return pin_refused(oid, m, burned)
    print("abyss open %s code=%s" % (oid[:6], m["view_code"]), flush=True)
    alert(m, "was opened (view code %s, item %s)" % (m["view_code"], oid[:6]))
    return _send_claimed(claimed, m, k2)


def _unb64u(s: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    except ValueError:
        return b""


def _send_claimed(claimed: str, m: dict, prefix: bytes = b""):
    """Stream the claimed ciphertext once, then delete it. prefix = K2 (32 bytes) for a PIN item, sent first in
    the same answer (in the body: never a header, which a proxy could log)."""
    try:
        f = open(claimed, "rb")
    except FileNotFoundError:                   # T1033 B6: already gone -> a clean 410, never a 500
        return err(410, "gone", state="gone")
    size = os.fstat(f.fileno()).st_size

    def chunks():
        try:
            if prefix:
                yield prefix
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                yield b
        finally:
            f.close()
            _unlink(claimed)                    # all sent, or the reader left: either way it is gone

    return StreamingResponse(chunks(), media_type="application/octet-stream", headers={
        "Content-Length": str(size + len(prefix)), "Cache-Control": "no-store", "X-View-Code": m["view_code"],
        "X-Opened-At": str(m["opened_at"])})


def _open_member(oid: str, m: dict, request):
    """Stream items: the ciphertext goes ONLY to the member that holds this session (abyss-rb network + rb token),
    once. Any outside browser gets 403, before or after the claim."""
    if not rb_token_ok(m, request):
        return err(403, "This one plays only as a stream.", state="stream-only")
    if not proof_ok(m, request):
        return err(403, "The key doesn't match.", state="bad-key")
    claimed = blob_path(oid) + ".open-" + secrets.token_hex(6)
    with _lock:
        m = read_meta(oid) or m
        src = m.get("rb_blob") or ""
        if m.get("burned_at") or m.get("rb_fetched") or not src.startswith("blob.stream-"):
            return err(410, "gone", state="gone")
        k2 = _unb64u((m.get("pin") or {}).get("k2") or "") if m.get("pin") else b""
        if m.get("pin") and len(k2) != 32:          # the PIN was checked at /stream; K2 goes only to this member
            return err(410, "gone", state="gone")
        try:
            os.rename(os.path.join(item_dir(oid), src), claimed)
        except OSError:
            return err(410, "gone", state="gone")
        forget_k2(m)
        m["rb_fetched"] = int(time.time())
        write_meta(oid, m)
    return _send_claimed(claimed, m, k2)


@app.post("/api/items/{oid}/burn")
async def burn(oid: str, request: Request):
    """The viewer saw a hint (every hint burns at once: tab hidden, blur, a lifted hold, capture keys, devtools...).
    Unopened: deleted now. During/after view: the ciphertext is already gone; the reason is recorded on the item.
    Needs the open proof (audit 3), so only someone with the key can burn. A stream session is ended too."""
    m = read_meta(oid)
    if not m:
        return err(410, "gone", state="gone")
    if not proof_ok(m, request):
        return err(403, "The key doesn't match.", state="bad-key")
    reason = re.sub(r"[^a-z0-9_-]", "", (request.query_params.get("reason") or "hint").lower())[:24] or "hint"
    with _lock:                                     # read-modify-write of meta: one burn at a time
        m = read_meta(oid) or m
        if m.get("burned_at") or m.get("finished_at"):
            # Later hints of the same view (e.g. blur, then hidden, then pagehide) are added to the note, so Jason
            # sees all of them. Bounded: 8 reasons, only within 30 s of the burn.
            rs = m.setdefault("burn_reasons", [m.get("burn_reason", "hint")] if m.get("burned_at") else [])
            if m.get("burned_at") and reason not in rs and len(rs) < MAX_REASONS \
                    and time.time() - m["burned_at"] <= REASON_WINDOW:
                rs.append(reason)
                write_meta(oid, m)
            return {"burned": True, "already": True}
        drop_blobs(oid)
        forget_k2(m)
        m["burned_at"] = int(time.time())
        m["burn_reason"] = reason
        m["burn_reasons"] = [reason]
        m["burned_during_view"] = bool(m.get("opened_at"))
        write_meta(oid, m)
    print("abyss burn %s reason=%s during_view=%s" % (oid[:6], reason, m["burned_during_view"]), flush=True)
    alert(m, "was burned %s: %s (item %s)" % ("during the view" if m["burned_during_view"] else "before opening",
                                             reason, oid[:6]))
    await rb_end_item(oid, "burn")
    return {"burned": True}


@app.post("/api/items/{oid}/passed")
async def passed(oid: str, request: Request):
    """Hold to play: the viewer passed part `part` (it is wiped there and can never come back in this view).
    done=1: the last part ended; the item ends quietly (no burn reason, no captured screen)."""
    m = read_meta(oid)
    if not m or not m.get("opened_at"):
        return err(410, "gone", state="gone")
    if not proof_ok(m, request):
        return err(403, "The key doesn't match.", state="bad-key")
    try:
        part = int(request.query_params.get("part", "-1"))
    except ValueError:
        part = -1
    n = len(m.get("parts") or [1])
    if not 0 <= part < n:
        return err(400, "bad part")
    done = request.query_params.get("done") == "1"
    with _lock:
        m = read_meta(oid) or m
        if m.get("burned_at") or m.get("finished_at"):
            return {"ok": True, "already": True}
        got = m.setdefault("parts_passed", [])
        if part not in got:
            got.append(part)
        if done:
            m["finished_at"] = int(time.time())
        drop_blobs(oid)                              # nothing of it may be fetched again (it never is, after open)
        write_meta(oid, m)
    if done:
        alert(m, "was viewed to the end (item %s)" % oid[:6])
        await rb_end_item(oid, "done")
    return {"ok": True}


# ------------------------------------------------------------------ Abyss Stream (abyss-rb members)
_rb_sessions: dict = {}                  # cookie sha256 -> session dict
_rb_lock = asyncio.Lock()
_rb_bg: set = set()                     # session-end tasks still running (kept referenced)


def rb_members() -> list:
    """Every abyss-rb member's address, from docker DNS (one A record per scaled container). No docker socket."""
    try:
        infos = socket.getaddrinfo(RB_SERVICE, RB_API_PORT, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return []
    return sorted({i[4][0] for i in infos})


async def rb_call(host: str, path: str, body=None, timeout=4.0):
    """One call to a member's supervisor API (internal network), authenticated with the shared secret. The body
    (it can hold the item key) is never logged. Returns (status, json) or (0, {}) when the member does not answer."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            hdr = {"X-Rb-Secret": RB_SECRET}
            url = "http://%s:%d%s" % (host, RB_API_PORT, path)
            r = await (c.post(url, json=body, headers=hdr) if body is not None else c.get(url, headers=hdr))
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {}
    except httpx.HTTPError:
        return 0, {}


async def rb_end(s: dict, why: str) -> None:
    """End one stream session: forget it, stop the member (it exits; restart: always brings a fresh one), mark the
    item, drop any ciphertext left. Idempotent."""
    if s.get("ended"):
        return
    s["ended"] = why
    _rb_sessions.pop(s["cookie_hash"], None)
    await rb_call(s["host"], "/stop", {}, timeout=3.0)
    oid = s["oid"]
    with _lock:
        m = read_meta(oid)
        if m:
            m["rb_ended"] = why
            forget_k2(m)
            write_meta(oid, m)
    drop_blobs(oid)
    album.rb_ended(oid, why)                        # an album stream alias: that view ends (a once link burns)
    print("abyss stream end %s why=%s" % (oid[:6], why), flush=True)
    for ws in list(s.get("sockets", [])):
        with contextlib.suppress(Exception):
            await ws.close(code=1000)


async def rb_end_item(oid: str, why: str) -> None:
    for s in list(_rb_sessions.values()):
        if s["oid"] == oid:
            await rb_end(s, why)


async def _rb_reaper():
    """Every 5 s: end sessions past the 10-minute cap, or never connected within 60 s."""
    while True:
        await asyncio.sleep(5)
        now = time.time()
        for s in list(_rb_sessions.values()):
            if now > s["expires"] or (not s["used"] and now - s["started"] > RB_CONNECT_WAIT):
                with contextlib.suppress(Exception):
                    await rb_end(s, "cap" if s["used"] else "no-connect")


def _rb_session(request_or_ws):
    tok = request_or_ws.cookies.get(RB_COOKIE) or ""
    if not tok or len(tok) > 100:
        return None
    s = _rb_sessions.get(hashlib.sha256(tok.encode()).hexdigest())
    if not s or s.get("ended") or time.time() > s["expires"]:
        return None
    return s


@app.post("/api/items/{oid}/stream")
async def stream_start(oid: str, request: Request):
    """Stream only: the recipient's page sends {k, w, h} (HTTPS body, never logged) with the open proof. Abyss
    claims the item (one view, atomic rename), starts a free member with {id, key, rb}, and answers with the
    one-time 10-minute cookie for /rb/ws. No free member: 503 and the item is left as it was."""
    if not (RB_SECRET and len(RB_SECRET) >= 32 and RB_NET):
        return err(503, "Stream only is not set up here.")
    m = read_meta(oid)
    if not m or m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
        return err(410, "gone", state="gone")
    if not m.get("stream"):
        return err(400, "This one is not stream only.")
    if not proof_ok(m, request):
        return err(403, "The key doesn't match.", state="bad-key")
    try:
        assert json_type(request)                   # audit #8c: a text/plain "simple" POST is refused
        j = await request.json()
        assert isinstance(j, dict)
    except (ValueError, AssertionError):
        return err(400, "bad request")
    key = str(j.get("k") or "")
    if not KEY_RE.match(key):
        return err(400, "bad key")
    if m.get("pin"):            # the same PIN gate as /open; K2 stays here until the member's own /open fetches it
        got = str(j.get("pin") or "").lower()
        got = got if PROOF_RE.match(got) else ""
        ip, bad = pin_pre(request, got)
        if bad:
            return bad
        wrong = False
        try:
            with _lock:
                m = read_meta(oid) or m
                if m.get("opened_at") or m.get("burned_at"):
                    return err(410, "gone", state="gone")
                wrong = not pin_match(m, got)
                burned = pin_wrong_locked(oid, m, ip) if wrong else False
        finally:
            if not wrong:                           # audit #11
                pin_ip_release(ip)
        if wrong:
            return pin_refused(oid, m, burned)
    try:
        w = max(320, min(1280, int(j.get("w") or 800)))
        h = max(320, min(1280, int(j.get("h") or 600)))
    except (TypeError, ValueError):
        w, h = 800, 600
    busy = err(503, "All stream viewers are busy. Try again in a minute.", state="busy")
    async with _rb_lock:
        hosts = await asyncio.to_thread(rb_members)
        free = []
        for host in hosts:
            code, st = await rb_call(host, "/state", timeout=2.0)
            if code == 200 and st.get("state") == "idle":
                free.append(host)
        if not free:
            return busy
        src = "blob.stream-" + secrets.token_hex(6)
        with _lock:
            try:
                os.rename(blob_path(oid), os.path.join(item_dir(oid), src))
            except OSError:
                return err(410, "gone", state="gone")
        rb = secrets.token_urlsafe(32)
        # The token hash is stored BEFORE the member starts: its Chromium can ask for the item within a second
        # (seen 2026-11-24: written after /start, the member's first request raced it and got 403).
        with _lock:
            m = read_meta(oid) or m
            m.update({"rb_blob": src, "rb_hash": hashlib.sha256(rb.encode()).hexdigest()})
            write_meta(oid, m)
        started = None
        for host in free:
            code, out = await rb_call(host, "/start", {"id": oid, "key": key, "rb": rb, "w": w, "h": h},
                                      timeout=20.0)
            if code == 200 and out.get("ws_user") and out.get("ws_pass"):
                started = (host, out)
                break
        key = ""
        if not started:                              # nothing was shown or sent: put the item back as it was
            with _lock:
                with contextlib.suppress(OSError):
                    os.rename(os.path.join(item_dir(oid), src), blob_path(oid))
                m = read_meta(oid) or m
                m.pop("rb_blob", None)
                m.pop("rb_hash", None)
                write_meta(oid, m)
            return busy
    host, out = started
    cookie = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        m = read_meta(oid) or m
        view_id = secrets.token_urlsafe(16)
        m.update({"opened_at": int(now), "view_id": view_id, "view_code": view_id[:6], "rb_started": int(now)})
        write_meta(oid, m)
    s = {"oid": oid, "host": host, "ws_port": int(out.get("ws_port") or 6080),
         "ws_auth": base64.b64encode(("%s:%s" % (out["ws_user"], out["ws_pass"])).encode()).decode(),
         "cookie_hash": hashlib.sha256(cookie.encode()).hexdigest(), "used": False, "started": now,
         "expires": now + RB_CAP, "sockets": []}
    _rb_sessions[s["cookie_hash"]] = s
    print("abyss stream %s code=%s" % (oid[:6], m["view_code"]), flush=True)
    alert(m, "was opened as a stream (view code %s, item %s)" % (m["view_code"], oid[:6]))
    resp = JSONResponse({"ws": "/rb/ws", "cap": RB_CAP, "view_code": m["view_code"]})
    secure = (PUBLIC_URL or str(request.base_url)).startswith("https:")
    resp.set_cookie(RB_COOKIE, cookie, max_age=RB_CAP, path="/rb/", httponly=True, samesite="strict", secure=secure)
    return resp


@app.get("/rb-auth")
async def rb_auth(request: Request):
    """Caddy forward_auth for /rb/*: 200 only while the stream cookie is valid AND not used yet (one-time)."""
    s = _rb_session(request)
    if not s or s["used"]:
        return err(401, "no stream session")
    return JSONResponse({"ok": True})


def _origin_ok(ws: WebSocket) -> bool:
    """Cross-site websocket hijacking guard: the Origin must be this site (PUBLIC_URL, else the Host header)."""
    return origin_ok(ws.headers)


@app.websocket("/rb/ws")
async def rb_ws(ws: WebSocket):
    """The recipient's noVNC websocket, bridged to the member's websockify (Basic auth with the per-session pair the
    member made). The HTTP gate middleware does not run for websockets, so the peer is checked here. The cookie
    works once: a second connect, or one after the cap, is refused. Either side closing ends the session."""
    import websockets                                            # uvicorn[standard] ships it (pinned)
    peer = ws.client.host if ws.client else ""
    s = _rb_session(ws)
    if peer not in ALLOWED_PEERS or not _origin_ok(ws) or not s or s["used"]:
        await ws.close(code=1008)
        return
    s["used"] = True
    url = "ws://%s:%d/websockify" % (s["host"], s["ws_port"])
    up = None
    for _ in range(20):                                         # websockify may still be starting: up to ~5 s
        try:
            up = await websockets.connect(url, subprotocols=["binary"], max_size=None, compression=None,
                                          additional_headers={"Authorization": "Basic " + s["ws_auth"]},
                                          open_timeout=3)
            break
        except (OSError, websockets.exceptions.WebSocketException, asyncio.TimeoutError):
            await asyncio.sleep(0.25)
    if up is None:
        await ws.close(code=1011)
        await rb_end(s, "member-unreachable")
        return
    want = ws.scope.get("subprotocols") or []
    await ws.accept(subprotocol="binary" if "binary" in want else None)
    s["sockets"].append(ws)

    async def down():                                           # member -> recipient
        async for msg in up:
            if isinstance(msg, bytes):
                await ws.send_bytes(msg)
            else:
                await ws.send_text(msg)

    async def upward():                                         # recipient -> member (pointer events only: -input MB)
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes") is not None:
                await up.send(msg["bytes"])
            elif msg.get("text") is not None:
                await up.send(msg["text"])

    tasks = [asyncio.create_task(down()), asyncio.create_task(upward())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED, timeout=max(1, s["expires"] - time.time()))
    finally:
        for t in tasks:
            t.cancel()
        # The handler can be cancelled when the recipient goes away; the end runs as its own task so the member is
        # always stopped (seen in the test: a cancelled finally never reached /stop).
        end = asyncio.create_task(rb_end(s, s.get("ended") or "disconnect"))
        _rb_bg.add(end)
        end.add_done_callback(_rb_bg.discard)
        with contextlib.suppress(BaseException):
            await up.close()
        with contextlib.suppress(BaseException):
            await asyncio.shield(end)
        with contextlib.suppress(BaseException):
            await ws.close(code=1000)


@app.get("/api/items")
async def mine(request: Request):
    """Jason's "opened" notes: his items (newest first), with when each was opened and every burn reason.
    No ids beyond a 6-character prefix (the id is half of a link credential) and no keys (never had them)."""
    me = admin(request)
    if not me:
        return err(403, "Only Jason can see Abyss notes.")
    rows = []
    with contextlib.suppress(OSError):
        for oid in os.listdir(DATA):
            m = read_meta(oid)
            if not m or m.get("by") != me:
                continue
            now = time.time()
            state = ("burned" if m.get("burned_at") else "done" if m.get("finished_at") else "opened" if m.get("opened_at")
                     else "expired" if now > m.get("expires_at", 0) else "waiting")
            rows.append({"id": oid[:6], "recipient": m.get("recipient", ""), "type": m.get("type", ""),
                         "created_at": m.get("created_at"), "expires_at": m.get("expires_at"), "state": state,
                         "opened_at": m.get("opened_at"), "view_code": m.get("view_code", ""),
                         "burned_at": m.get("burned_at"), "burned_during_view": m.get("burned_during_view", False),
                         "burn_reasons": m.get("burn_reasons") or ([m["burn_reason"]] if m.get("burn_reason") else []),
                         "hold": m.get("hold", True), "parts": len(m.get("parts") or [1]),
                         "stream": bool(m.get("stream")), "parts_passed": len(m.get("parts_passed") or []),
                         "finished_at": m.get("finished_at"), "stream_end": m.get("rb_ended", ""),
                         "pin": bool(m.get("pin")), "pin_tries": int((m.get("pin") or {}).get("tries", 0))})
    rows.sort(key=lambda r: r.get("created_at") or 0, reverse=True)
    return {"items": rows[:MINE_LIMIT]}


# ------------------------------------------------------------------ library picker (step 5)
_lib_cache = {"at": 0.0, "rows": []}
_lib_lock = threading.Lock()


def _hidden(name: str) -> bool:
    """Skipped while walking and refused when served: dot folders/files, Synology @eaDir/#recycle, upload staging."""
    return name.startswith((".", "@", "#"))


def _walk_root(name: str, base: str, budget: list) -> list:
    """Media files under one root, newest first later. Symlinks are never followed (scandir without follow)."""
    rows, todo = [], [base]
    while todo and budget[0] > 0:
        d = todo.pop()
        try:
            it = os.scandir(d)
        except OSError:
            continue
        with it:
            for e in it:
                budget[0] -= 1
                if budget[0] <= 0:
                    break
                if _hidden(e.name):
                    continue
                try:
                    if e.is_dir(follow_symlinks=False):
                        todo.append(e.path)
                        continue
                    if not e.is_file(follow_symlinks=False):
                        continue
                    ext = os.path.splitext(e.name)[1].lower()
                    if ext not in LIB_MEDIA:
                        continue
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                rel = os.path.relpath(e.path, base).replace(os.sep, "/")
                rows.append({"root": name, "path": rel, "name": e.name,
                             "type": "image" if ext in LIB_IMAGE else "video",
                             "size": st.st_size, "mtime": int(st.st_mtime), "too_big": st.st_size > LIB_MAX})
    return rows


def _lib_rows(fresh: bool = False) -> list:
    """Every listed library file, newest first; one walk reused for LIB_TTL seconds."""
    with _lib_lock:
        if not fresh and _lib_cache["at"] and time.time() - _lib_cache["at"] < LIB_TTL:
            return _lib_cache["rows"]
        budget, rows = [LIB_SCAN_CAP], []
        for name, base in LIB_ROOTS.items():
            rows += _walk_root(name, base, budget)
        rows.sort(key=lambda r: r["mtime"], reverse=True)
        _lib_cache.update(at=time.time(), rows=rows)
        return rows


def lib_resolve(root: str, rel: str):
    """(real path, mime, size) of one library file, or (None, http code, reason). PATH-TRAVERSAL SAFE: the path is
    resolved (symlinks included) and must stay inside the root's real path; only listed media extensions; no hidden
    parts; a regular file; at most LIB_MAX bytes."""
    base = LIB_ROOTS.get(root or "")
    if not base:
        return None, 404, "no such library"
    if not rel or len(rel) > 1024 or "\x00" in rel or rel.startswith("/") or "\\" in rel:
        return None, 400, "bad path"
    parts = rel.split("/")
    if any(p in ("", ".", "..") or _hidden(p) for p in parts):
        return None, 400, "bad path"
    ext = os.path.splitext(parts[-1])[1].lower()
    if ext not in LIB_MEDIA:
        return None, 415, "only photos and videos"
    full = os.path.realpath(os.path.join(base, *parts))
    try:
        if os.path.commonpath([base, full]) != base or full == base:
            return None, 400, "bad path"
    except ValueError:
        return None, 400, "bad path"
    if os.path.splitext(full)[1].lower() not in LIB_MEDIA:           # a symlink to a non-media file
        return None, 415, "only photos and videos"
    try:
        st = os.stat(full)
    except OSError:
        return None, 404, "not found"
    if not stat.S_ISREG(st.st_mode):
        return None, 404, "not found"
    if st.st_size > LIB_MAX:
        return None, 413, "Too big: %d MB at most." % (LIB_MAX // 1048576)
    return full, LIB_MEDIA[os.path.splitext(full)[1].lower()], st.st_size


@app.get("/api/library")
async def library(request: Request):
    """Jason's recent library photos/videos (newest first), filtered by name (q) and root, LIB_PAGE at a time."""
    if not admin(request):
        return err(403, "Only Jason can see the library.")
    if not LIB_ROOTS:
        return err(404, "No library is set up.", state="off")
    q = (request.query_params.get("q") or "").strip().casefold()[:80]
    root = (request.query_params.get("root") or "").strip().lower()
    try:
        offset = max(0, int(request.query_params.get("offset") or 0))
    except ValueError:
        offset = 0
    rows = await asyncio.to_thread(_lib_rows, request.query_params.get("fresh") == "1")
    hits = [r for r in rows if (not root or r["root"] == root) and (not q or q in r["name"].casefold())]
    return {"roots": sorted(LIB_ROOTS), "total": len(hits), "offset": offset, "max_mb": LIB_MAX // 1048576,
            "items": hits[offset:offset + LIB_PAGE]}


def _thumb(full: str) -> bytes:
    from PIL import Image, ImageOps                             # imported here: only the picker needs Pillow
    with Image.open(full) as im:
        im.draft("RGB", (THUMB_PX * 2, THUMB_PX * 2))           # JPEG: decode at a smaller scale (fast on a NAS)
        im = ImageOps.exif_transpose(im)
        im.thumbnail((THUMB_PX, THUMB_PX))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=72)
        return out.getvalue()


@app.get("/api/library/thumb")
async def library_thumb(request: Request):
    """A small JPEG of one library photo, made in memory (never written anywhere). Videos have none (415)."""
    if not admin(request):
        return err(403, "Only Jason can see the library.")
    full, mime, size = lib_resolve(request.query_params.get("root", ""), request.query_params.get("path", ""))
    if not full:
        return err(mime, size)
    if not mime.startswith("image/") or size > THUMB_SRC_MAX:
        return err(415, "no thumbnail")
    try:
        data = await asyncio.to_thread(_thumb, full)
    except Exception as e:                                       # a damaged or odd photo: the tile shows its name
        print("abyss thumb failed:", type(e).__name__, flush=True)
        return err(415, "no thumbnail")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})     # audit 12


@app.get("/api/library/file")
async def library_file(request: Request):
    """One library file's bytes for Jason's browser, which encrypts them before anything is uploaded."""
    if not admin(request):
        return err(403, "Only Jason can see the library.")
    full, mime, size = lib_resolve(request.query_params.get("root", ""), request.query_params.get("path", ""))
    if not full:
        return err(mime, size)
    return _send_file(full, mime)


def _send_file(full: str, mime: str):
    """Stream one read-only file to Jason's browser (no-store, attachment), re-checking the size cap on the open
    file (it may have grown since the check)."""
    try:
        f = open(full, "rb")
    except OSError:
        return err(404, "not found")
    real = os.fstat(f.fileno()).st_size
    if real > LIB_MAX:                                           # grew since the check
        f.close()
        return err(413, "Too big: %d MB at most." % (LIB_MAX // 1048576))

    def chunks():
        try:
            left = real
            while left > 0:
                b = f.read(min(1 << 20, left))
                if not b:
                    break
                left -= len(b)
                yield b
        finally:
            f.close()

    return StreamingResponse(chunks(), media_type=mime, headers={
        "Content-Length": str(real), "Cache-Control": "no-store", "Content-Disposition": "attachment"})


# ------------------------------------------------------------------ Find (step 3, 2026-11-24)
# Same gates as the library picker: Caddy forward_auth + admin_only on /api/library/* (so no Caddy change), the
# proxy secret, then admin() here. GET only: nothing here writes anywhere; the sources are mounted read-only.
_thumb_gate = threading.BoundedSemaphore(3)                     # bounded memory: 3 photo decodes at a time


@app.get("/api/library/find")
async def find_search(request: Request):
    """Search every Find source (newest first): q (name/folder words), kind, src, from/to (YYYY-MM-DD), offset."""
    if not admin(request):
        return err(403, "Only Jason can search files.")
    if not find.SOURCES:
        return err(404, "Find is not set up.", state="off")
    qp = request.query_params
    try:
        offset = min(max(0, int(qp.get("offset") or 0)), 100000)
    except ValueError:
        offset = 0
    return await asyncio.to_thread(find.search, (qp.get("q") or "")[:120], (qp.get("kind") or "").strip(),
                                   (qp.get("src") or "").strip().lower(), (qp.get("from") or "")[:10],
                                   (qp.get("to") or "")[:10], offset, LIB_MAX)


@app.get("/api/library/find/thumb")
async def find_thumb(request: Request):
    """A small JPEG of one found photo, made in memory (never written anywhere)."""
    if not admin(request):
        return err(403, "Only Jason can search files.")
    full, mime, size = await asyncio.to_thread(find.resolve, request.query_params.get("src", ""),
                                               request.query_params.get("path", ""), THUMB_SRC_MAX, True)
    if not full:
        return err(mime, size)

    def make():
        with _thumb_gate:
            return _thumb(full)
    try:
        data = await asyncio.to_thread(make)
    except Exception as e:                                       # a damaged or odd photo: the row shows its kind
        print("abyss find thumb failed:", type(e).__name__, flush=True)
        return err(415, "no thumbnail")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/library/find/file")
async def find_file(request: Request):
    """One found file's bytes for Jason's browser, which encrypts them before anything is uploaded."""
    if not admin(request):
        return err(403, "Only Jason can search files.")
    full, mime, size = await asyncio.to_thread(find.resolve, request.query_params.get("src", ""),
                                               request.query_params.get("path", ""), LIB_MAX)
    if not full:
        return err(mime, size)
    return _send_file(full, mime)


# T1016 (2026-11-24): several Find picks -> one .zip, made HERE (Jason: "if a simple container can zip it like 7z or
# Linux, super fast and cheap, let's do that"). Python zipfile, streamed through a small bounded queue (the
# container is read_only: no temp file; memory = 8 chunks of 1 MB at most). STORED for already-compressed media
# (photos, videos, sounds, PDFs: deflating them only costs CPU), DEFLATE level 1 for anything else. Same gates and
# same per-file checks as /find/file (find.resolve: path-traversal safe, sendable types, online source), 20 files
# and LIB_MAX in all. The browser then encrypts the zip like any pick, so a link stays end-to-end. Plain .zip,
# never .7z: a phone opens it without an app.
ZIP_STORED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".mp4", ".m4v", ".webm", ".mov", ".mp3", ".m4a",
                  ".aac", ".ogg", ".opus", ".flac", ".wav", ".pdf", ".zip"}


def _zip_names(paths):
    """Base names, made unique the way zip.js does: "a.jpg", "a (2).jpg"."""
    seen, out = set(), []
    for pth in paths:
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", os.path.basename(pth)).lstrip(".")[:200] or "file"
        stem, ext = os.path.splitext(name)
        cand, i = name, 2
        while cand.lower() in seen:
            cand, i = "%s (%d)%s" % (stem, i, ext), i + 1
        seen.add(cand.lower())
        out.append(cand)
    return out


class _QueueWriter(io.RawIOBase):
    """A write-only, unseekable stream into a bounded queue (zipfile then writes data descriptors)."""
    def __init__(self, q):
        self.q = q

    def writable(self):
        return True

    def write(self, b):
        self.q.put(bytes(b), timeout=60)          # a reader that went away ends the zip after 60 s, not never
        return len(b)


def _zip_worker(found, q):
    import zipfile
    try:
        with zipfile.ZipFile(_QueueWriter(q), "w", allowZip64=False) as zf:
            for (full, _mime, _size), name in zip(found, _zip_names([x[0] for x in found])):
                st = os.stat(full)
                zi = zipfile.ZipInfo(name, time.localtime(max(st.st_mtime, 315532800))[:6])
                if os.path.splitext(name)[1].lower() in ZIP_STORED_EXT:
                    zi.compress_type = zipfile.ZIP_STORED
                else:
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    zi._compresslevel = 1          # a ZipInfo slot in 3.12 (an alias of compress_level in 3.13+)
                with open(full, "rb") as src, zf.open(zi, "w") as dst:
                    while True:
                        chunk = src.read(1048576)
                        if not chunk:
                            break
                        dst.write(chunk)
        q.put(None, timeout=60)
    except Exception as e:                                       # the reader sees a cut stream, never a path
        print("abyss find zip failed:", type(e).__name__, flush=True)
        try:
            q.put(e, timeout=5)
        except Exception:
            pass


@app.get("/api/library/find/zip")
async def find_zip(request: Request):
    """Several found files as one .zip (src=&path= pairs, in order). Jason's browser encrypts it before upload."""
    if not admin(request):
        return err(403, "Only Jason can search files.")
    srcs, paths = request.query_params.getlist("src"), request.query_params.getlist("path")
    if not srcs or len(srcs) != len(paths) or len(srcs) > MAX_PARTS:
        return err(400, "1 to %d files (src and path pairs)." % MAX_PARTS)
    found, total = [], 0
    for sv, pv in zip(srcs, paths):
        full, mime, size = await asyncio.to_thread(find.resolve, sv, pv, LIB_MAX)
        if not full:
            return err(mime, "%s: %s" % (os.path.basename(pv)[:80], size))
        total += size
        if total > LIB_MAX:
            return err(413, "Too big: %d MB at most in all." % (LIB_MAX // 1048576))
        found.append((full, mime, size))
    import queue
    q = queue.Queue(maxsize=8)
    threading.Thread(target=_zip_worker, args=(found, q), daemon=True).start()

    async def body():
        while True:
            item = await asyncio.to_thread(q.get)
            if item is None:
                return
            if isinstance(item, Exception):
                raise RuntimeError("zip failed")
            yield item
    return StreamingResponse(body(), media_type="application/zip", headers={
        "Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="Novashare-files.zip"',
        "X-Content-Type-Options": "nosniff"})


# ------------------------------------------------------------------ Albums (2026-11-24, album.py)
# Imported LAST: album.py does `import app as core` and uses the helpers above (admin, pin_*, rb_*, alert file).
import album                    # noqa: E402
import share                    # noqa: E402  (shareable links: album records with share=true, share.py)
import trim                     # noqa: E402  (trimmer "Save to library", trim.py)
import managed                  # noqa: E402  (managed shares: named items, versions, limits, guests; managed.py)

app.include_router(album.router)
app.include_router(share.router)
app.include_router(trim.router)
app.include_router(managed.router)
import ownerpin                 # noqa: E402  (owner PIN for albums + managed shares, 2026-11-24; ownerpin.py)
app.include_router(ownerpin.router)
import pieces                   # noqa: E402  (T1084, 2026-11-29: big uploads in pieces under 100 MB; pieces.py)
app.include_router(pieces.router)
