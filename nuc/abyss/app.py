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
    POST /api/items/{id}/burn      the viewer saw a capture hint: burn now (later hints of the same view are added)
    GET  /api/library              step 5, admin: recent photos/videos in the read-only library mounts (search, roots)
    GET  /api/library/thumb        step 5, admin: a small JPEG of one library photo (made in memory, never stored)
    GET  /api/library/file         step 5, admin: one library file's bytes, for the BROWSER to encrypt like an upload
    GET  /healthz                  any peer (Novashare's gateway table checks it over the docker network)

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
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import io
import socket
import stat
import struct
import threading
import time

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse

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
PER_HOUR = 30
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
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+")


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
    tmp = meta_path(oid) + ".tmp"
    with open(tmp, "w") as f:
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
    for n in ("meta.json", "meta.json.tmp"):
        _unlink(os.path.join(item_dir(oid), n))
    with contextlib.suppress(OSError):
        os.rmdir(item_dir(oid))


def sweep(now: float | None = None) -> dict:
    """Unopened past expiry: deleted. Opened/burned records past 7 days: deleted. Upload leftovers > 1 h: deleted."""
    now = time.time() if now is None else now
    out = {"expired": 0, "records": 0, "parts": 0}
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
        if done and now - done > 3600:
            drop_blobs(oid)                             # a claim whose stream never ran: its ciphertext goes too
        if done and now - done > KEEP_RECORD:
            drop_item(oid)
            out["records"] += 1
        elif not done and now > m.get("expires_at", 0):
            drop_item(oid)
            out["expired"] += 1
    return out


async def _sweeper():
    while True:
        try:
            await asyncio.to_thread(sweep)
        except Exception as e:                          # keep sweeping; say why once per failure
            print("abyss sweep failed:", type(e).__name__, flush=True)
        await asyncio.sleep(SWEEP_EVERY)


@contextlib.asynccontextmanager
async def lifespan(_app):
    os.makedirs(DATA, mode=0o700, exist_ok=True)
    task = asyncio.create_task(_sweeper())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="abyss", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


# ------------------------------------------------------------------ gate + headers
@app.middleware("http")
async def gate(request: Request, call_next):
    """Unknown peers refused (only Caddy and the healthcheck talk to us); cross-site POSTs refused; strict headers."""
    peer = request.client.host if request.client else ""
    # Step 5: GET /healthz answers any peer (it only says {"ok": true|false}) so Novashare's gateway table can
    # check Abyss over the docker network (http://abyss:8300/healthz). Everything else stays peer-gated.
    open_health = request.method == "GET" and request.url.path == "/healthz"
    if peer not in ALLOWED_PEERS and not open_health:
        return JSONResponse({"error": "not allowed from this address"}, status_code=403)
    if request.method == "POST" and (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":
        return JSONResponse({"error": "not allowed from another site"}, status_code=403)
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers.setdefault("Cache-Control", "no-store")
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), display-capture=()"
    # Step 5: /new?from=novashare is opened by Novashare with window.open and talks back by postMessage. COOP
    # same-origin would cut that window off from its opener (window.opener = null), so only that page gets
    # unsafe-none. The viewer and everything else keep same-origin.
    handoff = request.url.path == "/new" and request.query_params.get("from") == "novashare"
    resp.headers["Cross-Origin-Opener-Policy"] = "unsafe-none" if handoff else "same-origin"
    return resp


def admin(request: Request) -> str:
    """The signed-in email if it is an Abyss admin, else ""."""
    email = (request.headers.get("x-auth-email") or "").strip().lower()
    return email if email and email in ADMINS else ""


def err(code: int, msg: str, **extra) -> JSONResponse:
    return JSONResponse({"error": msg, **extra}, status_code=code)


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
    try:
        fd = os.open(ALERT_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line.encode("utf-8", "replace"))
        finally:
            os.close(fd)
    except OSError as e:
        print("abyss alert not written:", type(e).__name__, flush=True)


# ------------------------------------------------------------------ pages
@app.get("/healthz")
async def healthz():
    ok = os.path.isdir(DATA) and os.access(DATA, os.W_OK)
    return JSONResponse({"ok": ok}, status_code=200 if ok else 503)


@app.get("/new")
async def new_page(request: Request):
    if not admin(request):
        return err(403, "Only Jason can make Abyss links.")
    # Step 5: send.js learns Novashare's origin (for the postMessage handoff) from a <meta> filled in here: the CSP
    # forbids inline script. The origin comes from the environment only, and only a plain scheme://host[:port].
    with open(os.path.join(STATIC, "send.html"), encoding="utf-8") as f:
        page = f.read()
    safe = HANDOFF_ORIGIN if re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", HANDOFF_ORIGIN) else ""
    return HTMLResponse(page.replace("@@HANDOFF_ORIGIN@@", safe))


@app.get("/v/{oid}")
async def view_page(oid: str):
    # The page holds nothing; it is the same for every id (the id is only read by its script).
    return FileResponse(os.path.join(STATIC, "view.html"), media_type="text/html; charset=utf-8")


@app.get("/static/{name}")
async def static(name: str):
    types = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
    ext = os.path.splitext(name)[1]
    if not re.match(r"^[a-z]+\.(js|css)$", name) or not os.path.isfile(os.path.join(STATIC, name)):
        return err(404, "not found")
    return FileResponse(os.path.join(STATIC, name), media_type=types[ext])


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
    for k, default in (("pin_wrapped", False), ("secure_only", False), ("hold", True)):
        if not isinstance(j.get(k, default), bool):
            return None, k + " must be true or false"
    # hold (step 3b, default on): the viewer shows the media only while a finger or mouse button is held on it.
    return {"type": typ, "expiry_hours": hours, "view_seconds": view, "recipient": label,
            # Step 5 (2026-11-24): the native apps were cancelled (Jason: web page only), so a NEW item can never be
            # app-only: secure_only is ignored and stored as false. Old items that have it are still refused in a
            # browser by open_once (they stay unopenable, as they were made).
            "pin_wrapped": j.get("pin_wrapped", False), "secure_only": False,
            "hold": j.get("hold", True), "parts": parts, "aad": parts is not None, "max_views": 1}, ""


async def shlink_short(long_url: str, expires_at: float):
    """A one-visit Shlink short URL for long_url, or (None, note). Never raises."""
    if not (SHLINK_URL and SHLINK_KEY):
        return None, "shlink not configured"
    body = {"longUrl": long_url, "maxVisits": 1, "findIfExists": False, "tags": ["abyss"],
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
    if declared and declared > limit:
        return err(413, "Too big: %d MB at most." % (MAX_BYTES // 1048576))
    now = time.time()
    with _lock:
        times = [t for t in _sent.get(me, []) if now - t < 3600]
        if len(times) >= PER_HOUR:
            _sent[me] = times
            return err(429, "That's %d in one hour. Try again later." % PER_HOUR)
        times.append(now)
        _sent[me] = times
    oid = secrets.token_urlsafe(16)
    while os.path.exists(item_dir(oid)):
        oid = secrets.token_urlsafe(16)
    os.makedirs(item_dir(oid), mode=0o700)
    part = blob_path(oid) + ".part"
    size = 0
    try:
        with open(part, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:                            # 12-byte iv + 16-byte tag per part
                    raise OverflowError
                f.write(chunk)
    except OverflowError:
        drop_item(oid)
        return err(413, "Too big: %d MB at most." % (MAX_BYTES // 1048576))
    except Exception:
        drop_item(oid)
        return err(400, "The upload stopped part way. Try again.")
    if size < PART_OVERHEAD + 1:                            # iv + tag + at least one byte
        drop_item(oid)
        return err(400, "empty upload")
    if meta["parts"] is None:
        meta["parts"] = [{"type": meta["type"], "size": size}]
    elif size != sum(p["size"] for p in meta["parts"]):     # all parts or none: a short or long body is refused
        drop_item(oid)
        return err(400, "The upload doesn't match its parts. Try again.")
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


@app.get("/api/items/{oid}")
async def info(oid: str):
    """Before opening: only what the viewer needs to ask for a PIN and say how long it lasts."""
    m = read_meta(oid)
    if not m or m.get("opened_at") or m.get("burned_at") or time.time() > m.get("expires_at", 0):
        return err(410, "gone", state="gone")
    return {"state": "ready", "type": m["type"], "view_seconds": m["view_seconds"], "recipient": m["recipient"],
            "pin_wrapped": m["pin_wrapped"], "secure_only": m["secure_only"], "hold": m.get("hold", True),
            "size": m["size"], "parts": m.get("parts") or [{"type": m["type"], "size": m["size"]}],
            "aad": bool(m.get("aad"))}


@app.post("/api/items/{oid}/open")
async def open_once(oid: str, request: Request):
    m = read_meta(oid)
    if not m or m.get("opened_at") or m.get("burned_at"):
        return err(410, "gone", state="gone")
    if time.time() > m.get("expires_at", 0):
        return err(410, "gone", state="gone")
    if m.get("secure_only") and not _app_ok(request):
        return err(403, "open in the Abyss app", state="secure-only")
    # ONCE: whoever renames it first has it; everybody after finds nothing.
    claimed = blob_path(oid) + ".open-" + secrets.token_hex(6)
    try:
        os.rename(blob_path(oid), claimed)
    except OSError:
        return err(410, "gone", state="gone")
    view_id = secrets.token_urlsafe(16)
    m["opened_at"] = int(time.time())
    m["view_id"] = view_id
    m["view_code"] = view_id[:6]
    write_meta(oid, m)
    print("abyss open %s code=%s" % (oid[:6], m["view_code"]), flush=True)
    alert(m, "was opened (view code %s, item %s)" % (m["view_code"], oid[:6]))
    f = open(claimed, "rb")
    size = os.fstat(f.fileno()).st_size

    def chunks():
        try:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                yield b
        finally:
            f.close()
            _unlink(claimed)                    # all sent, or the reader left: either way it is gone

    return StreamingResponse(chunks(), media_type="application/octet-stream", headers={
        "Content-Length": str(size), "Cache-Control": "no-store", "X-View-Code": m["view_code"],
        "X-Opened-At": str(m["opened_at"])})


@app.post("/api/items/{oid}/burn")
async def burn(oid: str, request: Request):
    """The viewer saw a capture hint (tab hidden, blur, PrintScreen, devtools). Unopened: deleted now.
    During/after view: the ciphertext is already gone; the reason is recorded on the item."""
    m = read_meta(oid)
    if not m:
        return err(410, "gone", state="gone")
    reason = re.sub(r"[^a-z0-9_-]", "", (request.query_params.get("reason") or "hint").lower())[:24] or "hint"
    with _lock:                                     # read-modify-write of meta: one burn at a time
        m = read_meta(oid) or m
        if m.get("burned_at"):
            # Later hints of the same view (e.g. blur, then hidden, then pagehide) are added to the note, so Jason
            # sees all of them. Bounded: 8 reasons, only within 30 s of the burn.
            rs = m.setdefault("burn_reasons", [m.get("burn_reason", "hint")])
            if reason not in rs and len(rs) < MAX_REASONS and time.time() - m["burned_at"] <= REASON_WINDOW:
                rs.append(reason)
                write_meta(oid, m)
            return {"burned": True, "already": True}
        drop_blobs(oid)
        m["burned_at"] = int(time.time())
        m["burn_reason"] = reason
        m["burn_reasons"] = [reason]
        m["burned_during_view"] = bool(m.get("opened_at"))
        write_meta(oid, m)
    print("abyss burn %s reason=%s during_view=%s" % (oid[:6], reason, m["burned_during_view"]), flush=True)
    alert(m, "was burned %s: %s (item %s)" % ("during the view" if m["burned_during_view"] else "before opening",
                                             reason, oid[:6]))
    return {"burned": True}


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
            state = ("burned" if m.get("burned_at") else "opened" if m.get("opened_at")
                     else "expired" if now > m.get("expires_at", 0) else "waiting")
            rows.append({"id": oid[:6], "recipient": m.get("recipient", ""), "type": m.get("type", ""),
                         "created_at": m.get("created_at"), "expires_at": m.get("expires_at"), "state": state,
                         "opened_at": m.get("opened_at"), "view_code": m.get("view_code", ""),
                         "burned_at": m.get("burned_at"), "burned_during_view": m.get("burned_during_view", False),
                         "burn_reasons": m.get("burn_reasons") or ([m["burn_reason"]] if m.get("burn_reason") else []),
                         "hold": m.get("hold", True), "parts": len(m.get("parts") or [1])})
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
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})


@app.get("/api/library/file")
async def library_file(request: Request):
    """One library file's bytes for Jason's browser, which encrypts them before anything is uploaded."""
    if not admin(request):
        return err(403, "Only Jason can see the library.")
    full, mime, size = lib_resolve(request.query_params.get("root", ""), request.query_params.get("path", ""))
    if not full:
        return err(mime, size)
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
