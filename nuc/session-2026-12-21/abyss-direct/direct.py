"""abyss-direct: RAM-only, one-time, end-to-end encrypted file relay (2026-12-21, P1-UI-abyss-novashare-simplify-memory-send).

WHAT IT IS: "Encrypted direct share - not saved". Jason's browser encrypts a file (AES-256-GCM, a new random key K per
send; K travels only in the link after "#", which browsers never send to a server) and uploads the ciphertext in
pieces. This process keeps that ciphertext in a Python bytearray in RAM and NOWHERE else: the container has no volumes,
a read-only root, no swap (compose: memswap_limit == mem_limit) and no access log. The first person who opens the link
and proves they hold K gets the bytes once; then the buffer is zeroed and dropped. Unopened: wiped 1 h after start.
Not finished: wiped after 10 min without a piece. A container restart wipes everything (by design).
Design + six answers: D:/scratchpad/nuc/session-2026-12-21/abyss-direct/DESIGN.md.

ROUTES (Caddy: abyss.example.com; /api/dsend/* behind forward_auth + admin_only; all of them log_skip)
    POST /api/dsend/start             admin  {total, proof_sha} -> {id, piece}     reserves total: 128 MB per account, 512 MB in all
    GET  /api/dsend/{id}              admin  -> {offset, total, state}             resume after a dropped signal
    PUT  /api/dsend/{id}?offset=N     admin  raw bytes <= PIECE; X-Piece-Sha256 optional -> {offset}
    POST /api/dsend/{id}/finish       admin  -> {id, path}                         twice = same answer
    POST /api/dsend/{id}/cancel       admin  -> {ok}
    GET  /api/dsend                   admin  -> {items: [...], reserved, cap}       Jason's live sends (Sent list)
    GET  /d/{id}                      public the download page (same page for every id: no existence oracle there)
    GET  /d/static/{name}             public d.js / dsend.js / d.css
    GET  /api/d/{id}                  public -> {size} or 410
    POST /api/d/{id}/take             public JSON {proof} -> the ciphertext once (claim BEFORE the first byte)
    GET  /healthz                     docker network only (not routed by Caddy)

AUTH: admin = X-Auth-Email in ABYSS_ADMIN_EMAILS AND Caddy's X-Abyss-Proxy secret (same rule as abyss/app.py admin()).
Each send is bound to the admin who started it. The take needs the open proof: start stores proof_sha = SHA-256(H),
H = HKDF-SHA256(K, salt empty, info "abyss-direct-open", 32 bytes); take sends H, compared in constant time. So the id
alone (seen by Cloudflare in the path) cannot burn a send, and the server never holds K.

LOGS: one line per sweep when something changed: counts and MB only. Never an id, a size per send, a name or a key.
TESTED: test_direct.py (cap, one take, expiry, auth, proof, nothing written) - see that file for the results.
"""
import asyncio
import collections
import contextlib
import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

MIB = 1048576
CAP = int(os.environ.get("DIRECT_CAP_MB", "512")) * MIB          # all live sends together (Jason 12-21: 512 MB)
USER_CAP = int(os.environ.get("DIRECT_USER_MB", "128")) * MIB    # per signed-in (SSO) account (Jason 12-21: 128 MB)
PIECE = int(os.environ.get("DIRECT_PIECE_MB", "32")) * MIB       # per PUT, well under Cloudflare Free's 100 MB
TTL = int(os.environ.get("DIRECT_TTL_S", "3600"))                # Jason 12-21: 1 h only
IDLE = int(os.environ.get("DIRECT_IDLE_S", "600"))               # unfinished and no piece for 10 min
SWEEP_EVERY = int(os.environ.get("DIRECT_SWEEP_S", "30"))
MAX_LIVE = 50
RATE_MIN, RATE_HOUR = 30, 300                                    # public requests per IP
ADMINS = {e.strip().lower() for e in os.environ.get("ABYSS_ADMIN_EMAILS", "").split(",") if e.strip()}
PROXY_SECRET = os.environ.get("ABYSS_PROXY_SECRET", "").strip()
ORIGIN = os.environ.get("ABYSS_PUBLIC_URL", "https://abyss.example.com").strip().rstrip("/")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
STATIC_FILES = {"d.js": "text/javascript", "dsend.js": "text/javascript", "d.css": "text/css"}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; media-src blob:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'; "
       "require-trusted-types-for 'script'")
GONE = "This link was already used or has expired. Ask for a new one."

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Send:
    """One send in RAM. buf is allocated once at start (total bytes) so the cap is real memory, not a promise."""
    __slots__ = ("id", "owner", "total", "buf", "received", "state", "created", "touched", "proof_sha", "busy")

    def __init__(self, sid: str, owner: str, total: int, proof_sha: bytes):
        self.id, self.owner, self.total, self.proof_sha = sid, owner, total, proof_sha
        self.buf = bytearray(total)
        self.received, self.state, self.busy = 0, "uploading", False
        self.created = self.touched = time.monotonic()


SENDS: dict = {}
STREAMING = [0]                 # bytes of sends already claimed and still being streamed out (count against the cap)
_hits: dict = collections.defaultdict(collections.deque)
_last_log: list = [None]


def reserved() -> int:
    return sum(s.total for s in SENDS.values()) + STREAMING[0]


def wipe(s: Send) -> None:
    """Zero the buffer in place (no copy left in a freed block), then drop it. Never raises."""
    z = bytes(min(MIB, len(s.buf)))
    for off in range(0, len(s.buf), MIB):
        n = min(MIB, len(s.buf) - off)
        s.buf[off:off + n] = z[:n]
    s.buf = bytearray()


def drop(sid: str) -> None:
    s = SENDS.pop(sid, None)
    if s is not None:
        wipe(s)


def sweep(now: float | None = None) -> int:
    """Wipe sends older than TTL, and unfinished sends idle for IDLE. Skips one with a piece in flight. -> count."""
    now = time.monotonic() if now is None else now
    gone = [s.id for s in SENDS.values() if not s.busy and
            (now - s.created >= TTL or (s.state == "uploading" and now - s.touched >= IDLE))]
    for sid in gone:
        drop(sid)
    return len(gone)


async def _sweeper() -> None:
    """Every SWEEP_EVERY s: sweep, and print one count line when something changed (no ids, no per-send sizes)."""
    while True:
        await asyncio.sleep(SWEEP_EVERY)
        n = sweep()
        line = (len(SENDS), reserved() // MIB)
        if n or line != _last_log[0]:
            print("direct: live=%d reserved_mb=%d swept=%d" % (line[0], line[1], n), flush=True)
            _last_log[0] = line


@contextlib.asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(_sweeper())
    yield
    task.cancel()
    for sid in list(SENDS):                      # shutting down: zero what is left before the process exits
        drop(sid)


app.router.lifespan_context = lifespan


# ---- helpers ---------------------------------------------------------------------------------------------------
def err(code: int, msg: str, **extra) -> JSONResponse:
    return JSONResponse({"error": msg, **extra}, status_code=code)


def proxied(request: Request) -> bool:
    got = (request.headers.get("x-abyss-proxy") or "").strip()
    return bool(PROXY_SECRET and got and hmac.compare_digest(got.encode(), PROXY_SECRET.encode()))


def admin(request: Request) -> str:
    """The signed-in admin's email, or "" (X-Auth-Email counts only with Caddy's proxy secret)."""
    if not proxied(request):
        return ""
    email = (request.headers.get("x-auth-email") or "").strip().lower()
    return email if email and email in ADMINS else ""


def client_ip(request: Request) -> str:
    """Cloudflare's CF-Connecting-IP when the request came through Caddy (the tunnel is the only way in), else peer."""
    if proxied(request):
        ip = (request.headers.get("cf-connecting-ip") or "").strip()
        if ip:
            return ip[:64]
        xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if xff:
            return xff[:64]
    return request.client.host if request.client else "?"


def limited(request: Request) -> bool:
    """True when this IP passed RATE_MIN a minute or RATE_HOUR an hour on the public routes."""
    now, q = time.monotonic(), _hits[client_ip(request)]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= RATE_HOUR or sum(1 for t in q if now - t <= 60) >= RATE_MIN:
        return True
    q.append(now)
    if len(_hits) > 10000:                       # bound the table: forget the quietest addresses
        for k in [k for k, v in _hits.items() if not v][:5000]:
            _hits.pop(k, None)
    return False


def mine(sid: str, me: str):
    s = SENDS.get(sid) if ID_RE.match(sid or "") else None
    return s if s is not None and s.owner == me else None


@app.middleware("http")
async def headers(request: Request, call_next):
    # Every state-changing request must come from this site's own pages: Origin == ABYSS_PUBLIC_URL exactly (as
    # abyss/app.py audit #8c). Stops another site from making a signed-in browser start, cancel or take a send.
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin", "") != ORIGIN:
        resp = err(403, "Not allowed from another site.")
    else:
        resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    resp.headers["Strict-Transport-Security"] = "max-age=31536000"
    return resp


# ---- admin: upload in pieces -----------------------------------------------------------------------------------
@app.post("/api/dsend/start")
async def start(request: Request):
    me = admin(request)
    if not me:
        return err(403, "Only Jason can send.")
    try:
        j = await request.json()
        total, proof_sha = j.get("total"), str(j.get("proof_sha") or "").lower()
        assert isinstance(total, int) and not isinstance(total, bool) and HEX64.match(proof_sha)
    except Exception:
        return err(400, "Body: {total: bytes, proof_sha: 64 hex}.")
    if not 1 <= total <= min(CAP, USER_CAP):
        return err(413, "Too big: %d MB at most." % (min(CAP, USER_CAP) // MIB))
    # No await from here to the insert: one event loop, so the check and the reservation are one step.
    if len(SENDS) >= MAX_LIVE:
        return err(429, "Too many sends waiting. Cancel some first.")
    mine_now = sum(x.total for x in SENDS.values() if x.owner == me)
    if mine_now + total > USER_CAP:
        free = max(0, USER_CAP - mine_now) // MIB
        return err(507, "Your direct shares can hold %d MB at a time (%d MB free). Wait until one is downloaded or "
                        "expires, or wipe one on the Sent page." % (USER_CAP // MIB, free), free_mb=free)
    if reserved() + total > CAP:
        free = max(0, CAP - reserved()) // MIB
        return err(507, "Direct share is full right now (%d MB free of %d). Try again after a link is used or "
                        "expires." % (free, CAP // MIB), free_mb=free)
    sid = secrets.token_urlsafe(16)
    SENDS[sid] = Send(sid, me, total, bytes.fromhex(proof_sha))
    return JSONResponse({"id": sid, "piece": PIECE, "ttl": TTL}, status_code=201)


@app.get("/api/dsend")
async def list_mine(request: Request):
    me = admin(request)
    if not me:
        return err(403, "Only Jason can see sends.")
    now = time.monotonic()
    items = [{"id": s.id, "total": s.total, "state": s.state, "expires_in": max(0, int(TTL - (now - s.created)))}
             for s in SENDS.values() if s.owner == me]
    return {"items": items, "reserved": sum(s.total for s in SENDS.values() if s.owner == me), "cap": USER_CAP}


@app.get("/api/dsend/{sid}")
async def status(sid: str, request: Request):
    s = mine(sid, admin(request))
    if s is None:
        return err(404, "No such send.")
    return {"offset": s.received, "total": s.total, "state": s.state}


@app.put("/api/dsend/{sid}")
async def put(sid: str, request: Request, offset: int = -1):
    s = mine(sid, admin(request))
    if s is None:
        return err(404, "No such send.")
    if s.state != "uploading":
        return err(409, "Already finished.", offset=s.received)
    if s.busy:
        return err(409, "busy", offset=s.received)
    if offset != s.received:
        return err(409, "Wrong offset.", offset=s.received)
    want = (request.headers.get("x-piece-sha256") or "").lower()
    if want and not HEX64.match(want):
        return err(400, "X-Piece-Sha256: 64 hex")
    s.busy = True
    pos, h = offset, hashlib.sha256()
    try:
        async for chunk in request.stream():
            if not chunk:
                continue
            if pos - offset + len(chunk) > PIECE:
                return err(413, "A piece is %d MB at most." % (PIECE // MIB), offset=s.received)
            if pos + len(chunk) > s.total:
                return err(413, "More bytes than the send said it would have.", offset=s.received)
            s.buf[pos:pos + len(chunk)] = chunk
            h.update(chunk)
            pos += len(chunk)
        if pos == offset:
            return err(400, "Empty piece.", offset=s.received)
        if want and not hmac.compare_digest(h.hexdigest(), want):
            return err(422, "The piece arrived damaged. Send it again.", offset=s.received)
        s.received, s.touched = pos, time.monotonic()        # all or nothing: only a whole piece moves the offset
        return {"offset": s.received}
    except Exception:
        return err(400, "The piece was cut off. Send it again.", offset=s.received)
    finally:
        s.busy = False


@app.post("/api/dsend/{sid}/finish")
async def finish(sid: str, request: Request):
    s = mine(sid, admin(request))
    if s is None:
        return err(404, "No such send.")
    if s.received != s.total:
        return err(409, "Not all pieces are here yet.", offset=s.received)
    s.state = "ready"
    return {"id": s.id, "path": "/d/" + s.id, "ttl": max(0, int(TTL - (time.monotonic() - s.created)))}


@app.post("/api/dsend/{sid}/cancel")
async def cancel(sid: str, request: Request):
    s = mine(sid, admin(request))
    if s is None:
        return err(404, "No such send.")
    if s.busy:
        return err(409, "busy")
    drop(sid)
    return {"ok": True}


# ---- public: the one take ---------------------------------------------------------------------------------------
@app.get("/d/{sid}")
async def page(sid: str):
    return FileResponse(os.path.join(STATIC, "d.html"), media_type="text/html")


@app.get("/d/static/{name}")
async def static(name: str):
    if name not in STATIC_FILES:
        return err(404, "Not found.")
    return FileResponse(os.path.join(STATIC, name), media_type=STATIC_FILES[name])


@app.get("/api/d/{sid}")
async def peek(sid: str, request: Request):
    if limited(request):
        return err(429, "Too many tries. Wait a minute.")
    s = SENDS.get(sid) if ID_RE.match(sid or "") else None
    if s is None or s.state != "ready":
        return err(410, GONE)
    return {"size": s.total}


@app.post("/api/d/{sid}/take")
async def take(sid: str, request: Request):
    if limited(request):
        return err(429, "Too many tries. Wait a minute.")
    try:
        proof = str((await request.json()).get("proof") or "").lower()
        assert HEX64.match(proof)
    except Exception:
        return err(400, "Body: {proof: 64 hex}.")
    s = SENDS.get(sid) if ID_RE.match(sid or "") else None
    if s is None or s.state != "ready":
        return err(410, GONE)
    if not hmac.compare_digest(hashlib.sha256(bytes.fromhex(proof)).digest(), s.proof_sha):
        return err(403, "This link is incomplete. Copy the whole link, including the part after #.")
    # Claim: no await between the checks above and here, so a second take finds nothing (410).
    SENDS.pop(sid, None)
    s.state = "taken"
    STREAMING[0] += s.total

    async def body():
        try:
            mv = memoryview(s.buf)
            for off in range(0, s.total, MIB):
                yield bytes(mv[off:off + MIB])
            mv.release()
        finally:                                # a broken download still burns the send (as Abyss once links)
            STREAMING[0] -= s.total
            wipe(s)

    return StreamingResponse(body(), media_type="application/octet-stream",
                             headers={"Content-Length": str(s.total)})


@app.get("/healthz")
async def healthz():
    return {"ok": True, "live": len(SENDS), "reserved_mb": reserved() // MIB, "cap_mb": CAP // MIB}
