"""album.py - Abyss "quick library" albums: /album (Jason) and /a/<token> (recipients), 2026-11-24.

Jason (11-24): "a quick library to share, with one-time burnable links like Grindr and other apps have, so I control
who has access. I make the album, edit it, add later or remove files; the URL manages access: the URL is the access,
the album (photos) is the content."

SIX ANSWERS (backend-design:design, 2026-11-24)
  1 Context: HTTP routes in the Abyss FastAPI app (one uvicorn process, app.py includes this router). Callers: Jason's
    /album page (admin, behind Caddy SSO + admin_only + the X-Abyss-Proxy secret) and the recipients' viewer page
    /a/<token> (public: the URL is the credential). Both are browser pages that retry on their own.
  2 Data: files under DATA (no database, like the items): albums/<aid>/album.json (mode 600, atomic replace) and
    albums/<aid>/i-<iid> (ciphertext, one per item); album-grants/<sha256(token)> = {"aid","gid"} (the token index).
    Album = {id, by, name_ct, wraps (K_album to Jason's Novashare devices), rwrap (K_album under the recovery
    code), settings {stream, hold, part_seconds}, items [{id, type, size, wrap}] in show order, grants [...]}.
    Grant = {id, label, kind once|open|until, until, th (token hash), proof, gwrap (K_album under the grant key),
    pin {salt, iter, k2, verifier, tries} | null, views, last_viewed, opened_at, revoked_at, burned_at, reasons,
    session {sh, at, items, fetched} | null}. Invariants: the server never holds a plaintext byte, an item key,
    K_album, a grant key or a PIN; a revoked or burned grant never comes back; a once grant opens at most once; the
    album outlives every grant.
  3 Failures: 400 bad request (plain words), 403 not admin / bad key (proof) / stream-only / PIN, 404 no such album
    or item (also another admin's album: existence never confirmed), 409 id taken, 410 gone (unknown, revoked,
    burned, expired grant: all the same answer), 413 too big, 429 limits, 503 stream busy. {"error", "state"?}.
  4 Authorization: /album* and /api/album/* are admin-only in app.gate (one central check, before any handler) AND
    in each handler (admin() again, then album.by == that admin, else 404). Grant routes: token -> index file ->
    grant; the open proof (HKDF of K1, only its SHA-256 stored) is required for open/burn/passed/stream, so a
    token without its #fragment opens nothing and burns nothing. Item fetches need the view session id the open
    answered (one session per view, each item once). Stream albums: item ciphertext only to the abyss-rb member.
  5 Idempotence and concurrency: every read-modify-write of album.json runs under one lock (_alock) with an atomic
    replace; ids the client picks (aid, iid, gid: AES-GCM additional data binds them) must be new (409 otherwise);
    revoke / burn / remove twice = 200 already; the once-claim is set in the same locked step as the session.
  6 Observability: one print line per change with 6-character id prefixes (never a token, key, PIN or email); the
    alert file gets opened / burned / revoked lines (label masked like the items); /healthz unchanged.

CRYPTO (all in the browser; album.js, aview.js; formats checked by test_album.py)
  K_album   32 random bytes per album. name_ct = iv12 | AES-GCM(K_album, name, aad "abyss-album/name/v1|<aid>").
  item      K_item 32 random bytes; blob = iv12 | AES-GCM(K_item, u16 mime len | mime | bytes,
            aad "abyss-album/item/v1|<aid>|<iid>"); wrap = iv12 | AES-GCM(K_album, K_item,
            aad "abyss-album/item-key/v1|<aid>|<iid>") (60 bytes).
  grant     K1 32 random bytes (the URL's #k=); PIN grants also K2 (32, kept here, released after a right PIN).
            KEK = HKDF-SHA256(K1 [|| K2], salt empty, info "abyss-album/grant-kek/v1");
            gwrap = iv12 | AES-GCM(KEK, K_album, aad "abyss-album/grant/v1|<aid>|<gid>"). proof = SHA-256(HKDF(K1,
            info "abyss-open")), as for items. PIN verifier = PBKDF2-SHA256(PIN, salt, 600 000), as for items.
            So the URL's fragment is what opens K_album; the fragment alone (without the server's gwrap) and the
            server alone (without the fragment) give nothing.
  devices   K_album wrapped to each of Jason's Novashare devices with Novashare's relay wrap (novashare/wrap/v1:
            X25519 ephemeral + X25519 static + ML-KEM-768, HKDF, AES-GCM), id "abyss-album/<aid>", done in the
            Novashare origin by its keyring page (novashare-keyring/), because the device private keys are
            non-extractable there.
  recovery  20 random bytes shown once as 32 base32 characters; KEK = HKDF(code, info "abyss-album/recovery/v1");
            rwrap = iv12 | AES-GCM(KEK, K_album, aad "abyss-album/recovery/v1|<aid>").
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse

import app as core                       # app.py imports this module at its END, so every helper below exists
import managed as core_managed           # managed.py: named items (late-bound: used only inside functions)

router = APIRouter()

ALBUMS = os.path.join(core.DATA, "albums")
GRANT_IX = os.path.join(core.DATA, "album-grants")
ID_RE = core.ID_RE                                       # 22 chars: aid, iid, gid, sid, stream alias
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")             # secrets.token_urlsafe(32): 256 bits
B64U_RE = re.compile(r"^[A-Za-z0-9_-]*$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
KINDS = ("once", "open", "until")
MAX_ITEMS = int(os.environ.get("ABYSS_ALBUM_ITEMS", "200"))
MAX_ALBUM_BYTES = int(os.environ.get("ABYSS_ALBUM_MAX_GB", "4")) * 1073741824
MAX_ALBUMS = 100
MAX_GRANTS = 100                                          # live + ended rows kept per album (oldest ended pruned)
MAX_WRAPS = 10                                            # Novashare: at most 10 live devices per person
SESSION_TTL = int(os.environ.get("ABYSS_ALBUM_SESSION", "1800"))   # one view: 30 minutes at most
MAX_UNTIL = 366 * 86400
JSON_MAX = 65536
PIN_LIFETIME_WRONG = 15                                   # wrong PINs in all on one link burn it (audit 2026-11-24 #7)
MAX_REASONS = 8
ITEM_MAX = core.MAX_BYTES + 28 + 2 + 255                  # iv + tag + u16 + the longest mime, around the file
WRAP_LEN = 60                                             # iv12 + 32-byte key + 16-byte tag
_alock = threading.Lock()
_aliases: dict = {}                                       # stream alias -> {aid, gid, sid, rb_hash, k2, expires, used}
# T1034 (2026-11-27): the event loop, saved by grant_stream (always on the loop) when it makes an alias. Every
# alias is made there, so whenever _end_aliases has an alias to end, this is set. Before: the sweep thread
# (app._sweeper runs album.sweep in asyncio.to_thread) had no loop, so an ended share's stream ran on to
# the 600 s reaper cap.
_LOOP: asyncio.AbstractEventLoop | None = None


# ------------------------------------------------------------------ small helpers
def _b64d(s, want=None, lo=None, hi=None) -> bytes | None:
    """Strict base64url (no padding) of `want` bytes (or lo..hi); None if anything is off."""
    if not isinstance(s, str) or len(s) > 4096 or not B64U_RE.match(s):
        return None
    try:
        raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    except ValueError:
        return None
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode() != s:          # canonical only
        return None
    if want is not None and len(raw) != want:
        return None
    if lo is not None and not lo <= len(raw) <= hi:
        return None
    return raw


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _err(code: int, msg: str, **extra) -> JSONResponse:
    return JSONResponse({"error": msg, **extra}, status_code=code)


def _gone() -> JSONResponse:
    """Unknown, revoked, burned and expired grants all get this same answer (no enumeration)."""
    return _err(410, "gone", state="gone")


def _adir(aid: str) -> str:
    return os.path.join(ALBUMS, aid)


def _apath(aid: str) -> str:
    return os.path.join(_adir(aid), "album.json")


def _ipath(aid: str, iid: str) -> str:
    return os.path.join(_adir(aid), "i-" + iid)


def read_album(aid: str):
    if not ID_RE.match(aid or ""):
        return None
    try:
        with open(_apath(aid)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_album(a: dict) -> None:
    """Atomic, mode 600 (a PIN grant's K2 and verifier live here until the grant ends)."""
    a["updated_at"] = int(time.time())
    p = _apath(a["id"])
    tmp = p + ".tmp-" + secrets.token_hex(6)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(a, f)
    os.replace(tmp, p)


def _ix_write(th: str, aid: str, gid: str) -> None:
    os.makedirs(GRANT_IX, mode=0o700, exist_ok=True)
    tmp = os.path.join(GRANT_IX, th + ".tmp-" + secrets.token_hex(6))
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump({"aid": aid, "gid": gid}, f)
    os.replace(tmp, os.path.join(GRANT_IX, th))


def _ix_drop(th: str) -> None:
    if HEX64.match(th or ""):
        with contextlib.suppress(OSError):
            os.remove(os.path.join(GRANT_IX, th))


def _ix_read(th: str):
    try:
        with open(os.path.join(GRANT_IX, th)) as f:
            j = json.load(f)
        return j if ID_RE.match(j.get("aid", "")) and ID_RE.match(j.get("gid", "")) else None
    except (OSError, ValueError, AttributeError):
        return None


def count_records(share: bool) -> int:
    """How many albums (share=False) or shares (share=True) exist. Reads each album.json (a few hundred at most)."""
    n = 0
    with contextlib.suppress(OSError):
        for name in os.listdir(ALBUMS):
            a = read_album(name) if ID_RE.match(name) else None
            n += 1 if a and _kind_ok(a, share) else 0
    return n


def _grant(a: dict, gid: str):
    return next((g for g in a.get("grants", []) if g["id"] == gid), None)


def _item(a: dict, iid: str):
    return next((i for i in a.get("items", []) if i["id"] == iid), None)


def _live(g: dict, now: float) -> bool:
    if g.get("revoked_at") or g.get("burned_at"):
        return False
    if g["kind"] == "once" and g.get("opened_at"):
        return False
    if g["kind"] == "until" and now >= g.get("until", 0):
        return False
    if g.get("max_views") and int(g.get("views", 0)) >= g["max_views"]:     # managed: used up (no new view)
        return False
    return True


def _state(g: dict, now: float) -> str:
    if g.get("revoked_at"):
        return "revoked"
    if g.get("burned_at"):
        return "burned"
    if g["kind"] == "until" and now >= g.get("until", 0):
        return "expired"
    if g["kind"] == "once" and g.get("opened_at"):
        return "viewing"
    if g.get("max_views") and int(g.get("views", 0)) >= g["max_views"]:
        return "viewing" if g.get("session") else "limit"
    return "live"


def _alert(a: dict, g: dict, what: str) -> None:
    """One line into the alert file (the host mails it). Album id and grant id cut to 6 characters, an email typed as
    the label masked. Never a token, a key or a PIN. Never raises."""
    if not core.ALERT_FILE:
        return
    label = core.EMAIL_RE.sub("[email]", str(g.get("label", "")))[:60]
    thing = ("shared " + {"image": "photo", "video": "video", "audio": "sound", "document": "document"}.get(
        (a.get("items") or [{}])[0].get("type"), "file")) if a.get("share") else "album"
    if a.get("managed"):                       # managed.py: Jason's short name (emails masked), plus Guest / loan
        thing = "named item %s%s" % (core.EMAIL_RE.sub("[email]", str(a.get("name", "")))[:32],
                                     " guest" if g.get("guest") else "")
    line = "%s abyss: %s %s link for %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                                                thing, a["id"][:6], label, what)
    core.write_alert(line, "album")            # T1031: shared writer, so a failed write reaches /healthz


def _say(msg: str) -> None:
    print("abyss album " + msg, flush=True)


async def _json(request: Request):
    """A small JSON object body ({} on anything else); bodies hold wraps and K2, never logged."""
    try:
        if int(request.headers.get("content-length") or "0") > JSON_MAX:
            return None
        body = b""
        # Audit 2026-11-24 #8c: a body must be declared application/json (no text/plain "simple" POST); an empty
        # body (a revoke) needs no type.
        typed = core.json_type(request)
        async for chunk in request.stream():          # bounded read: a chunked body has no Content-Length (audit)
            body += chunk
            if len(body) > JSON_MAX:
                return None
        if body and not typed:
            return None
        j = json.loads(body or b"{}")
    except (ValueError, TypeError):
        return None
    return j if isinstance(j, dict) else None


def _me(request: Request) -> str:
    """The admin's email (app.gate already refused everyone else on these paths; checked again here)."""
    return core.admin(request)


def _rkind(a: dict) -> str:
    """What a record is: "managed" (managed.py named item), "share" (share.py) or "album"."""
    return "managed" if a.get("managed") else "share" if a.get("share") else "album"


def _kind_ok(a, share) -> bool:
    """Shares (share.py) and managed named items (managed.py, 2026-11-24) live in the same folder and format as
    albums but never answer another kind's route: each side 404s the others. share: False (album), True (share) or
    "managed"."""
    want = share if isinstance(share, str) else ("share" if share else "album")
    return bool(a) and _rkind(a) == want


def _mine(request: Request, aid: str, share: bool = False):
    """(email, album) when the album exists AND belongs to this admin; (email, None) otherwise (404, no leak)."""
    me = _me(request)
    a = read_album(aid) if me else None
    return me, (a if a and a.get("by") == me and _kind_ok(a, share) else None)


def _streamy(a: dict, g: dict | None) -> bool:
    """Stream only: an album/share setting, or one managed link's mode (managed.py)."""
    return bool(a["settings"].get("stream")) or bool(g and g.get("mode") == "stream")


def _view_items(a: dict, g: dict) -> list:
    """The items a view of this link gets. Albums and shares: all (in order). Managed: ONE version, the link's
    pinned one or the newest, never a swept one ([] when it is gone)."""
    if not a.get("managed"):
        return a["items"]
    vs = [i for i in a["items"] if not i.get("swept_at")]
    if g.get("version"):
        vs = [i for i in vs if i["id"] == g["version"]]
    return vs[-1:]


def _guest_slow(g: dict, request: Request):
    """Guest links (managed.py) get a stricter per-address limit on top of the gate's: a 429 answer, or None."""
    if g and g.get("guest") and not core.ip_ok("guest:" + core.client_ip(request), core.GUEST_IP_LIMIT):
        return _err(429, "Too many tries from this address. Wait a few minutes.", state="slow")
    return None


def _mextra(a: dict, g: dict) -> dict:
    """What a managed link's viewer may know: limits, version, Guest / loan labels (never a key or count of PINs)."""
    if not a.get("managed"):
        return {}
    v = (_view_items(a, g) or [{}])[0]
    out = {"managed": True, "name": a.get("name", ""), "mode": g.get("mode"), "guest": bool(g.get("guest")),
           "loan": bool(g.get("loan")), "zip": bool(g.get("zip")), "version": v.get("n"),
           "pinned": bool(g.get("version")), "download": g.get("mode") == "download",
           "views_left": (g["max_views"] - int(g.get("views", 0))) if g.get("max_views") else None,
           "downloads_left": (g["max_downloads"] - int(g.get("downloads", 0))) if g.get("max_downloads") else None}
    if v.get("name_ct"):
        out.update(name_ct=v["name_ct"], name_aad="abyss-managed/vname/v1|%s|%s" % (a["id"], v["id"]))
    return out


# ------------------------------------------------------------------ validation of client-made blobs
def _wraps_ok(ws) -> list | None:
    """Device wraps from the Novashare keyring (novashare/wrap/v1). Shapes only: the server cannot check them."""
    if not isinstance(ws, list) or len(ws) > MAX_WRAPS:
        return None
    out, seen = [], set()
    for w in ws:
        if not isinstance(w, dict):
            return None
        d = {"device_id": str(w.get("device_id") or ""), "sender_id": str(w.get("sender_id") or ""),
             "device_fp": str(w.get("device_fp") or ""), "eph_pub": w.get("eph_pub"), "kem_ct": w.get("kem_ct"),
             "wrapped_key": w.get("wrapped_key")}
        if not (ID_RE.match(d["device_id"]) and ID_RE.match(d["sender_id"]) and HEX64.match(d["device_fp"])
                and _b64d(d["eph_pub"], 32) and _b64d(d["kem_ct"], 1088) and _b64d(d["wrapped_key"], WRAP_LEN)):
            return None
        if d["device_id"] in seen:
            return None
        seen.add(d["device_id"])
        out.append(d)
    return out


def _pwrap_ok(w) -> dict | None:
    """Owner-PIN wrap (ownerpin.py, 2026-11-24): {salt: 16 bytes, box: iv + 32-byte key + tag} base64url; else None."""
    if not isinstance(w, dict) or not _b64d(w.get("salt"), 16) or not _b64d(w.get("box"), WRAP_LEN):
        return None
    return {"salt": w["salt"], "box": w["box"]}


def _settings_ok(j: dict, base: dict | None = None) -> dict | None:
    s = dict(base or {"stream": False, "hold": True, "part_seconds": 5})
    for k in ("stream", "hold"):
        if k in j:
            if not isinstance(j[k], bool):
                return None
            s[k] = j[k]
    if "part_seconds" in j:
        v = j["part_seconds"]
        if v not in core.PART_SECONDS or isinstance(v, bool):
            return None
        s["part_seconds"] = v
    if s["part_seconds"] == 0 and not s["hold"]:            # "until the finger lifts" needs hold to play
        return None
    return s


def _name_ok(v) -> bool:
    return _b64d(v, lo=29, hi=12 + 16 + 400) is not None


# ------------------------------------------------------------------ pages and the installable app
def _static_page(name: str) -> HTMLResponse:
    with open(os.path.join(core.STATIC, name), encoding="utf-8") as f:
        return HTMLResponse(f.read())


@router.get("/album")
async def album_root():
    return Response(status_code=308, headers={"Location": "/album/"})


@router.get("/album/")
async def album_page(request: Request):
    if not _me(request):
        return _err(403, "Only Jason can edit albums.")
    page = _static_page("album.html")
    safe = core.HANDOFF_ORIGIN if re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", core.HANDOFF_ORIGIN) else ""
    return HTMLResponse(page.body.decode().replace("@@KEYRING_ORIGIN@@", safe))


@router.get("/album/sw.js")
async def album_sw(request: Request):
    """The share-target service worker (scope /album/). Served from here so its scope can be /album/."""
    if not _me(request):
        return _err(403, "Only Jason can edit albums.")
    return FileResponse(os.path.join(core.STATIC, "albumsw.js"), media_type="text/javascript; charset=utf-8",
                        headers={"Service-Worker-Allowed": "/album/", "Cache-Control": "no-cache"})


MANIFEST = {
    "name": "Abyss albums", "short_name": "Abyss", "id": "/album/", "start_url": "/album/", "scope": "/album/",
    "display": "standalone", "background_color": "#07050d", "theme_color": "#07050d",
    "description": "Jason's Abyss albums: share photos by link, revoke any link.",
    "icons": [{"src": "/album/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
              {"src": "/album/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    # Web Share Target (Synology Photos / Google Photos -> Share -> Abyss). The POST never reaches this server: the
    # service worker (albumsw.js) answers it and hands the files to the /album/ page, which encrypts them.
    "share_target": {"action": "/album/share", "method": "POST", "enctype": "multipart/form-data",
                     "params": {"title": "title", "text": "text",
                                "files": [{"name": "files", "accept": ["image/*", "video/*", "application/pdf"]}]}},
}


@router.get("/album/manifest.webmanifest")
async def album_manifest():
    """Public (Caddy too): Chrome may fetch the manifest without the sign-in cookie. Holds no secret."""
    return JSONResponse(MANIFEST, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})


_icons: dict = {}


def _icon(px: int) -> bytes:
    """The Abyss hole (black disc, orange ring, purple orbit) drawn with Pillow once per size, kept in memory."""
    if px not in _icons:
        import io
        from PIL import Image, ImageDraw
        s = px * 4
        im = Image.new("RGB", (s, s), (7, 5, 13))
        d = ImageDraw.Draw(im)
        c, r = s // 2, int(s * 0.26)
        d.ellipse((c - int(s * .40), c - int(s * .12), c + int(s * .40), c + int(s * .12)), outline=(179, 136, 255),
                  width=max(4, s // 40))
        d.ellipse((c - r - s // 40, c - r - s // 40, c + r + s // 40, c + r + s // 40), fill=(255, 138, 61))
        d.ellipse((c - r, c - r, c + r, c + r), fill=(0, 0, 0))
        out = io.BytesIO()
        im.resize((px, px), Image.LANCZOS).save(out, "PNG")
        _icons[px] = out.getvalue()
    return _icons[px]


@router.get("/album/icon-{px}.png")
async def album_icon(px: int):
    if px not in (192, 512):
        return _err(404, "not found")
    return Response(_icon(px), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


@router.post("/album/share")
async def album_share_fallback(request: Request):
    """Reached only when the service worker is NOT running (first share before the app was opened once). The body
    (plaintext photos) is never read or stored: the phone is sent to the page, which says to share again."""
    return Response(status_code=303, headers={"Location": "/album/?share=lost"})


@router.get("/a/{token}")
async def grant_page(token: str):
    """The recipients' viewer page (the same bytes for every token of a kind; only its script reads the token).
    A live share link that is not Stream only gets the share viewer (sview: view + Download); everything else,
    unknown tokens included, gets the album viewer, which shows "This link has ended" for a dead token."""
    a, g = _by_token(token)
    if g and (a.get("share") or (a.get("managed") and g.get("mode") == "download")) and not _streamy(a, g) \
            and _live(g, time.time()):
        return FileResponse(os.path.join(core.STATIC, "sview.html"), media_type="text/html; charset=utf-8")
    return FileResponse(os.path.join(core.STATIC, "aview.html"), media_type="text/html; charset=utf-8")


def is_alias(oid: str) -> bool:
    """True while a stream alias exists: /v/<alias> then serves the album viewer to the stream member."""
    s = _aliases.get(oid)
    return bool(s and time.time() < s["expires"])


# ------------------------------------------------------------------ admin: albums
@router.get("/api/album/list")
async def list_albums(request: Request):
    me = _me(request)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    out, now = [], time.time()
    with contextlib.suppress(OSError):
        for aid in os.listdir(ALBUMS):
            a = read_album(aid)
            if not a or a.get("by") != me or _rkind(a) != "album":
                continue
            out.append({"id": a["id"], "name_ct": a["name_ct"], "created_at": a["created_at"],
                        "updated_at": a.get("updated_at"), "items": len(a["items"]),
                        "bytes": sum(i["size"] for i in a["items"]), "wraps": a["wraps"], "pwrap": a.get("pwrap"),
                        "live_links": sum(1 for g in a["grants"] if _live(g, now)), "settings": a["settings"]})
    out.sort(key=lambda r: r["updated_at"] or 0, reverse=True)
    return {"albums": out}


@router.post("/api/album/new")
async def new_album(request: Request):
    me = _me(request)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    j = await _json(request)
    if j is None:
        return _err(400, "bad request")
    aid = str(j.get("id") or "")
    wraps = _wraps_ok(j.get("wraps", []))
    settings = _settings_ok(j)
    if not ID_RE.match(aid):
        return _err(400, "id: 22 base64url characters")
    if not _name_ok(j.get("name_ct")):
        return _err(400, "name_ct: the encrypted name")
    if wraps is None:
        return _err(400, "wraps: up to %d device wraps" % MAX_WRAPS)
    if not _b64d(j.get("rwrap"), WRAP_LEN):
        return _err(400, "rwrap: the recovery wrap (60 bytes)")
    if settings is None:
        return _err(400, "settings: stream/hold true or false, " + core.PART_SECONDS_TEXT[13:])
    pwrap = _pwrap_ok(j.get("pwrap"))
    if j.get("pwrap") is not None and not pwrap:
        return _err(400, "pwrap: the owner-PIN wrap {salt, box}")
    now = int(time.time())
    with _alock:
        os.makedirs(ALBUMS, mode=0o700, exist_ok=True)
        if count_records(False) >= MAX_ALBUMS:
            return _err(429, "%d albums at most." % MAX_ALBUMS)
        try:
            os.mkdir(_adir(aid), 0o700)
        except FileExistsError:
            return _err(409, "That album id is taken. Try again.")
        write_album({"v": 1, "id": aid, "by": me, "created_at": now, "name_ct": j["name_ct"], "wraps": wraps,
                     "rwrap": j["rwrap"], "settings": settings, "items": [], "grants": [],
                     **({"pwrap": pwrap} if pwrap else {})})
    _say("new %s (devices %d)" % (aid[:6], len(wraps)))
    return JSONResponse({"id": aid}, status_code=201)


def _grant_row(g: dict, now: float) -> dict:
    """What /album shows about a link: never the token hash, the proof, the wrap, K2 or the PIN verifier."""
    return {"id": g["id"], "label": g["label"], "kind": g["kind"], "until": g.get("until"), "state": _state(g, now),
            "created_at": g["created_at"], "views": g.get("views", 0), "last_viewed": g.get("last_viewed"),
            "revoked_at": g.get("revoked_at"), "burned_at": g.get("burned_at"), "reasons": g.get("reasons", []),
            "pin": bool(g.get("pin")), "pin_tries": int((g.get("pin") or {}).get("tries", 0)),
            **({k: g.get(k) for k in ("mode", "version", "last_version", "last_used", "max_views", "max_downloads",
                                      "downloads", "zip", "guest", "loan")} if "mode" in g else {})}


@router.get("/api/album/{aid}")
async def get_album(aid: str, request: Request):
    me, a = _mine(request, aid)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a:
        return _err(404, "No such album.")
    now = time.time()
    return {"id": a["id"], "name_ct": a["name_ct"], "wraps": a["wraps"], "rwrap": a["rwrap"], "pwrap": a.get("pwrap"),
            "settings": a["settings"], "created_at": a["created_at"], "updated_at": a.get("updated_at"),
            "items": [{"id": i["id"], "type": i["type"], "size": i["size"], "wrap": i["wrap"]} for i in a["items"]],
            "grants": [_grant_row(g, now) for g in reversed(a["grants"])]}


async def _edit(request: Request, aid: str, fn, share: bool = False):
    """Load the album (admin + owner, else 403/404), run fn(album, body) under the lock; fn returns a response or
    None (= write and answer {"ok": true}). share=True: the same for a share (share.py), never an album."""
    me, a = _mine(request, aid, share)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a:
        return _err(404, "No such album.")
    j = await _json(request)
    if j is None:
        return _err(400, "bad request")
    with _alock:
        a = read_album(aid)
        if not a or a.get("by") != me or not _kind_ok(a, share):
            return _err(404, "No such album.")
        out = fn(a, j)
        if out is None:
            write_album(a)
            return {"ok": True}
        return out


@router.post("/api/album/{aid}/rename")
async def rename(aid: str, request: Request):
    def fn(a, j):
        if not _name_ok(j.get("name_ct")):
            return _err(400, "name_ct: the encrypted name")
        a["name_ct"] = j["name_ct"]
    return await _edit(request, aid, fn)


@router.post("/api/album/{aid}/settings")
async def settings(aid: str, request: Request):
    def fn(a, j):
        s = _settings_ok(j, a["settings"])
        if s is None:
            return _err(400, "settings: stream/hold true or false, " + core.PART_SECONDS_TEXT[13:])
        if s["stream"] and any(i["type"] not in ("image", "video") for i in a["items"]):
            return _err(400, "Stream only works for photos and videos. Remove the others first.")
        a["settings"] = s
    return await _edit(request, aid, fn)


@router.post("/api/album/{aid}/wraps")
async def rewrap(aid: str, request: Request):
    """Re-lock K_album to Jason's devices as they are now (a new phone, a revoked one)."""
    def fn(a, j):
        w = _wraps_ok(j.get("wraps"))
        if not w:
            return _err(400, "wraps: 1 to %d device wraps" % MAX_WRAPS)
        a["wraps"] = w
    return await _edit(request, aid, fn)


@router.post("/api/album/{aid}/order")
async def reorder(aid: str, request: Request):
    def fn(a, j):
        order = j.get("order")
        ids = [i["id"] for i in a["items"]]
        if not isinstance(order, list) or sorted(map(str, order)) != sorted(ids):
            return _err(400, "order: every item id once")
        by = {i["id"]: i for i in a["items"]}
        a["items"] = [by[x] for x in order]
    return await _edit(request, aid, fn)


@router.delete("/api/album/{aid}")
async def delete_album(aid: str, request: Request):
    return await delete_record(aid, request, False)


async def delete_record(aid: str, request: Request, share: bool):
    """The whole album (or share): every link dies with it (index files first), then the ciphertext, the folder."""
    me, a = _mine(request, aid, share)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a:
        return _err(404, "No such album.")
    with _alock:
        a = read_album(aid) or a
        if a.get("by") != me or not _kind_ok(a, share):
            return _err(404, "No such album.")
        for g in a["grants"]:
            _ix_drop(g.get("th", ""))
        _end_aliases(aid, None)
        with contextlib.suppress(OSError):
            for n in os.listdir(_adir(aid)):
                if n.startswith(("i-", "album.json")):
                    with contextlib.suppress(OSError):
                        os.remove(os.path.join(_adir(aid), n))
        with contextlib.suppress(OSError):
            os.rmdir(_adir(aid))
    _say("deleted %s" % aid[:6])
    return {"ok": True}


# ------------------------------------------------------------------ admin: items
@router.post("/api/album/{aid}/items")
async def add_item(aid: str, request: Request):
    return await put_item(aid, request, False)


def _put_rules(share):
    """(managed, max_items, full message) for put_item / item_check: a share holds 1, a managed item MAX_VERSIONS."""
    managed = share == "managed"
    max_items = 1 if share is True else core.MAX_VERSIONS if managed else MAX_ITEMS
    full = "A share holds one file. Make a new share for another." if share is True else \
        "%d versions at most. Make a new named item." % core.MAX_VERSIONS if managed else \
        "%d items at most in one album." % MAX_ITEMS
    return managed, max_items, full


def item_check(a: dict, share, raw_meta: str):
    """(meta, None) when X-Abyss-Meta {id, type, size, wrap[, name_ct]} may go into album `a`, else (None, error).
    T1084 (autopilot 2026-11-29): moved out of put_item unchanged, so pieces.start and pieces.finish run the same
    rules as a one-request upload (finish runs it again: the album may have filled up or ended meanwhile)."""
    managed, max_items, full = _put_rules(share)
    try:
        m = json.loads(raw_meta or "")
        assert isinstance(m, dict)
    except (ValueError, AssertionError):
        return None, _err(400, "bad meta")
    iid, typ, size = str(m.get("id") or ""), m.get("type"), m.get("size")
    if not ID_RE.match(iid) or typ not in core.TYPES:
        return None, _err(400, "id (22 characters) and type (image, video, audio, document)")
    if not isinstance(size, int) or isinstance(size, bool) or not core.PART_OVERHEAD < size <= ITEM_MAX:
        return None, _err(400 if not isinstance(size, int) or size <= core.PART_OVERHEAD else 413,
                          "size: 1 byte to %d MB" % (core.MAX_BYTES // 1048576))
    if not _b64d(m.get("wrap"), WRAP_LEN):
        return None, _err(400, "wrap: the item key wrap (60 bytes)")
    if managed and not _name_ok(m.get("name_ct")):
        return None, _err(400, "name_ct: the encrypted file name of this version")
    if a["settings"].get("stream") and typ not in ("image", "video"):
        return None, _err(400, "This album is Stream only: photos and videos only.")
    if a.get("ended_at"):
        return None, _err(410, "This share has ended.", state="gone")
    if len(a["items"]) >= max_items:
        return None, _err(409 if share is True else 413, full)
    if sum(i["size"] for i in a["items"]) + size > MAX_ALBUM_BYTES:
        return None, _err(413, "The album is full (%d GB)." % (MAX_ALBUM_BYTES // 1073741824))
    return m, None


def item_commit(aid: str, me: str, share, m: dict, part: str):
    """Move the finished ciphertext file `part` (exactly m["size"] bytes, checked by the caller) into the album under
    the album lock, re-checking owner / kind / ended / id taken / full there. Removes `part` on refusal.
    T1084 (autopilot 2026-11-29): moved out of put_item unchanged; pieces.finish calls it with its own .part
    (DATA/uploads, same filesystem as DATA/albums, so os.replace stays a rename)."""
    managed, max_items, full = _put_rules(share)
    iid, typ, size = m["id"], m["type"], m["size"]
    final = _ipath(aid, iid)
    with _alock:
        a = read_album(aid)
        if not a or a.get("by") != me or not _kind_ok(a, share) or a.get("ended_at"):
            with contextlib.suppress(OSError):
                os.remove(part)
            return _err(404, "No such album.")
        if _item(a, iid) or os.path.exists(final):
            with contextlib.suppress(OSError):
                os.remove(part)
            return _err(409, "That item id is taken. Try again.")
        if len(a["items"]) >= max_items:
            with contextlib.suppress(OSError):
                os.remove(part)
            return _err(409 if share is True else 413, full)
        os.replace(part, final)
        row = {"id": iid, "type": typ, "size": size, "wrap": m["wrap"], "added_at": int(time.time())}
        if managed:                                    # a new VERSION: numbered 1, 2, 3... (never reused)
            row.update(n=max([int(i.get("n", 0)) for i in a["items"]] + [0]) + 1, name_ct=m["name_ct"])
        a["items"].append(row)
        write_album(a)
    _say("item + %s/%s (%d bytes)" % (aid[:6], iid[:6], size))
    return JSONResponse({"id": iid}, status_code=201)


async def put_item(aid: str, request: Request, share: bool):
    """One encrypted item (body = iv12 | AES-GCM ciphertext) with X-Abyss-Meta {id, type, size, wrap}. A share
    (share=True) holds exactly one item, added once before its first link. Bodies over 90 MB come through
    pieces.py instead (T1084), which calls item_check + item_commit the same way."""
    me, a = _mine(request, aid, share)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a:
        return _err(404, "No such album.")
    m, refused = item_check(a, share, request.headers.get("x-abyss-meta"))
    if refused:
        return refused
    iid, size = m["id"], m["size"]
    final = _ipath(aid, iid)
    part = final + ".part-" + secrets.token_hex(6)
    got = 0
    try:
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            async for chunk in request.stream():
                got += len(chunk)
                if got > size:
                    raise OverflowError
                f.write(chunk)
    except OverflowError:
        with contextlib.suppress(OSError):
            os.remove(part)
        return _err(413, "The upload is bigger than it said.")
    except Exception as e:                            # T1033 B5: disconnect 400, disk full 507, disk 503
        with contextlib.suppress(OSError):
            os.remove(part)
        return core.upload_failed(e, "album")
    if got != size:
        with contextlib.suppress(OSError):
            os.remove(part)
        return _err(400, "The upload doesn't match its size. Try again.")
    return item_commit(aid, me, share, m, part)


@router.delete("/api/album/{aid}/items/{iid}")
async def remove_item(aid: str, iid: str, request: Request):
    """Removed from the album and its ciphertext deleted. Open links stop seeing it at once (a view in progress
    cannot fetch it any more either)."""
    me, a = _mine(request, aid)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a:
        return _err(404, "No such album.")
    with _alock:
        a = read_album(aid)
        if not a or a.get("by") != me:
            return _err(404, "No such album.")
        if not _item(a, iid):
            return {"ok": True, "already": True}
        a["items"] = [i for i in a["items"] if i["id"] != iid]
        with contextlib.suppress(OSError):
            os.remove(_ipath(aid, iid))
        write_album(a)
    _say("item - %s/%s" % (aid[:6], iid[:6]))
    return {"ok": True}


def _send_blob(path: str):
    try:
        f = open(path, "rb")
    except OSError:
        return _err(404, "not found")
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
    return StreamingResponse(chunks(), media_type="application/octet-stream",
                             headers={"Content-Length": str(size), "Cache-Control": "no-store"})


@router.get("/api/album/{aid}/items/{iid}")
async def admin_item(aid: str, iid: str, request: Request):
    """Jason's own copy of an item's ciphertext (thumbnails on /album are decrypted in his browser)."""
    me, a = _mine(request, aid)
    if not me:
        return _err(403, "Only Jason can edit albums.")
    if not a or not ID_RE.match(iid) or not _item(a, iid):
        return _err(404, "not found")
    return _send_blob(_ipath(aid, iid))


# ------------------------------------------------------------------ admin: links (grants)
@router.post("/api/album/{aid}/grants")
async def new_grant(aid: str, request: Request):
    return await make_grant(aid, request, False)


async def make_grant(aid: str, request: Request, share: bool):
    """A new link. Body {id, label, kind, until?, gwrap, proof, pin?: {salt, iter, k2, verifier}} (K2 and the
    verifier in the BODY: Caddy logs headers). Answers the token ONCE; only its SHA-256 is kept.
    share=True (share.py): kind "until" (an END SHARE DATE) or, since 2026-11-24 (Jason: "No end date"), "open"
    (until revoked; the share gets no_end and is never swept by date). The share must hold its item and not have
    ended; its ends_at moves to the latest end date of its dated links (the sweep deletes the ciphertext then)."""
    token = secrets.token_urlsafe(32)

    def fn(a, j):
        if share is True and (a.get("ended_at") or not a["items"]):
            return _err(410, "This share has ended." if a.get("ended_at") else "Add the file first.", state="gone")
        gid, label, kind = str(j.get("id") or ""), str(j.get("label") or "").strip(), j.get("kind")
        now = int(time.time())
        if not ID_RE.match(gid):
            return _err(400, "id: 22 base64url characters")
        if _grant(a, gid):
            return _err(409, "That link id is taken. Try again.")
        if not core.LABEL_RE.match(label):
            return _err(400, "label: 1-60 characters, no < or >")
        if kind not in KINDS:
            return _err(400, "kind: once, open or until")
        if share is True and kind not in ("until", "open"):
            return _err(400, "A shareable link has an end share date or none (until revoked).")
        extra = core_managed.grant_fields(a, j, kind) if share == "managed" else {}
        if isinstance(extra, JSONResponse):
            return extra
        until = None
        if kind == "until":
            until = j.get("until")
            if not isinstance(until, int) or isinstance(until, bool) or not now + 60 <= until <= now + MAX_UNTIL:
                return _err(400, "until: a time from 1 minute to 1 year ahead")
        if not _b64d(j.get("gwrap"), WRAP_LEN):
            return _err(400, "gwrap: the album key wrap (60 bytes)")
        proof = str(j.get("proof") or "").lower()
        if not HEX64.match(proof):
            return _err(400, "proof: 64 hex characters")
        pin = j.get("pin")
        if pin is not None:
            if not isinstance(pin, dict) or not core.SALT_RE.match(str(pin.get("salt") or "")) \
                    or pin.get("iter") != core.PIN_ITER or isinstance(pin.get("iter"), bool) \
                    or not HEX64.match(str(pin.get("verifier") or "")):
                return _err(400, "pin: {salt, iter: %d, k2, verifier}" % core.PIN_ITER)
            k2 = _b64d(pin.get("k2"), 32)
            if not k2 or k2 == bytes(32):
                return _err(400, "pin.k2: 32 bytes")
            pin = {"salt": pin["salt"], "iter": core.PIN_ITER, "k2": pin["k2"], "verifier": pin["verifier"],
                   "tries": 0}
        live = [g for g in a["grants"] if _live(g, now)]
        if len(live) >= MAX_GRANTS:
            return _err(429, "%d live links at most. Revoke some first." % MAX_GRANTS)
        # T1033 B9 (2026-11-27): drop the oldest ENDED row with no view in progress, and its index file. Before,
        # a once link being viewed (opened_at set, session live) counted as ended and could be cut mid-view, and
        # the dropped row's index file stayed forever (the sweep only sees rows still in the album).
        while len(a["grants"]) >= MAX_GRANTS:
            old = next((g for g in a["grants"] if not _live(g, now) and not g.get("session")), None)
            if old is None:
                return _err(429, "Older links are still being viewed. Try again in a few minutes.")
            a["grants"].remove(old)
            _ix_drop(old.get("th") or "")
        th = _sha(token)
        a["grants"].append({"id": gid, "label": label, "kind": kind, "until": until, "created_at": now, "th": th,
                            "proof": proof,           # SHA-256 of HKDF(K1, "abyss-open"), made by the browser
                            "gwrap": j["gwrap"], "pin": pin, "views": 0, "last_viewed": None, "opened_at": None,
                            "revoked_at": None, "burned_at": None, "reasons": [], "session": None})
        if share is True and kind == "open":
            a["no_end"] = True
        elif share is True:
            a["ends_at"] = max(int(a.get("ends_at") or 0), until)
        if share == "managed":
            a["grants"][-1].update(extra)
        _ix_write(th, a["id"], gid)
        return None
    out = await _edit(request, aid, fn, share)
    if isinstance(out, dict) and out.get("ok"):
        _say("link + %s" % aid[:6])
        return JSONResponse({"token": token, "path": "/a/" + token}, status_code=201)
    return out


@router.post("/api/album/{aid}/grants/{gid}/revoke")
async def revoke(aid: str, gid: str, request: Request):
    return await revoke_grant(aid, gid, request, False)


async def revoke_grant(aid: str, gid: str, request: Request, share: bool):
    """Kills this one URL (index file gone, any open view's session too). The album and other links stay."""
    hit = {}

    def fn(a, j):
        g = _grant(a, gid)
        if not g:
            return _err(404, "No such link.")
        if g.get("revoked_at"):
            return {"ok": True, "already": True}
        g["revoked_at"] = int(time.time())
        g["session"] = None
        if g.get("pin"):
            g["pin"].pop("k2", None)
            g["pin"].pop("verifier", None)
        _ix_drop(g.get("th", ""))
        _end_aliases(aid, gid)
        hit.update(a=a, g=g)
    out = await _edit(request, aid, fn, share)
    if hit:
        _say("link revoked %s/%s" % (aid[:6], gid[:6]))
        _alert(hit["a"], hit["g"], "was revoked")
    return out


# ------------------------------------------------------------------ recipients (the URL is the access)
def _by_token(ref: str):
    """(album, grant) for a live token, else (None, None). Unknown and dead look the same."""
    if not TOKEN_RE.match(ref or ""):
        return None, None
    ix = _ix_read(_sha(ref))
    if not ix:
        return None, None
    a = read_album(ix["aid"])
    g = _grant(a, ix["gid"]) if a else None
    if not g or not hmac.compare_digest(g.get("th", ""), _sha(ref)):
        return None, None
    return a, g


def _proof_ok(g: dict, request: Request) -> bool:
    """The viewer sends HKDF(K1, "abyss-open") hex in X-Abyss-Proof; the grant keeps its SHA-256."""
    got = (request.headers.get("x-abyss-proof") or "").strip().lower()
    if not HEX64.match(got):
        return False
    return hmac.compare_digest(hashlib.sha256(bytes.fromhex(got)).hexdigest(), g.get("proof", ""))


def _member(request: Request, ref: str):
    """A stream member's request for its alias: rb network + the session's rb token. The alias dict or None."""
    s = _aliases.get(ref)
    if not s or time.time() > s["expires"] or not ID_RE.match(ref or ""):
        return None
    peer = request.client.host if request.client else ""
    tok = (request.query_params.get("rb") or "").strip()
    if not (core.rb_peer(peer) and tok and len(tok) < 100):
        return None
    return s if hmac.compare_digest(_sha(tok), s["rb_hash"]) else None


def _info(a: dict, g: dict) -> dict:
    out = {"state": "ready", "kind": g["kind"], "label": g["label"], "until": g.get("until"),
           "count": len(_view_items(a, g)), "types": sorted({i["type"] for i in _view_items(a, g)}),
           "stream": _streamy(a, g), "hold": a["settings"].get("hold", True),
           "part_seconds": a["settings"].get("part_seconds", 5), "pin": bool(g.get("pin")),
           "share": bool(a.get("share")), "download": bool(a.get("share") and a["settings"].get("download"))}
    out.update(_mextra(a, g))
    if g.get("pin"):
        out.update({"pin_salt": g["pin"]["salt"], "pin_iter": g["pin"]["iter"]})
    return out


@router.get("/api/a/{ref}")
async def grant_info(ref: str, request: Request):
    s = _member(request, ref)
    if s:
        a = read_album(s["aid"])
        g = _grant(a, s["gid"]) if a else None
        if not g or g.get("revoked_at") or g.get("burned_at"):
            return _gone()
        out = _info(a, g)
        out["view_code"] = s["view_code"]
        return out
    a, g = _by_token(ref)
    if not g or not _live(g, time.time()):
        return _gone()
    return _guest_slow(g, request) or _info(a, g)


def _session_out(a: dict, g: dict, sid: str, view_code: str, k2: bytes) -> dict:
    return {"sid": sid, "view_code": view_code, "gid": g["id"], "aid": a["id"], "gwrap": g["gwrap"],
            "name_ct": a["name_ct"], "k2": _b64e(k2) if k2 else "", "label": g["label"], "kind": g["kind"],
            "hold": a["settings"].get("hold", True), "part_seconds": a["settings"].get("part_seconds", 5),
            "share": bool(a.get("share")),
            "download": bool(a.get("share") and a["settings"].get("download")) or g.get("mode") == "download",
            "until": g.get("until"), "items": [{"id": i["id"], "type": i["type"], "size": i["size"], "wrap": i["wrap"]}
                                                for i in _view_items(a, g)]} | _mextra(a, g)


def _pin_check_locked(a: dict, g: dict, got: str, ip: str):
    """With _alock: (ok, burned). A wrong PIN counts on the link and the address; the 5th burns the link. A right
    PIN resets the count (a long-lived link survives the odd typo; guessing still needs 5 in a row)."""
    p = g["pin"]
    want = str(p.get("verifier") or "")
    if HEX64.match(got or "") and HEX64.match(want) and hmac.compare_digest(bytes.fromhex(got), bytes.fromhex(want)):
        p["tries"] = 0
        core.pin_ip_release(ip)                       # audit #11: a right PIN gives the address reservation back
        return True, False
    p["tries"] = int(p.get("tries", 0)) + 1           # the address hit was reserved by core.pin_pre (audit #11)
    # Audit 2026-11-24 #7: a right PIN resets the in-a-row count, so a lifetime count of wrong PINs per link burns
    # it too (PIN_LIFETIME_WRONG) and every alert line shows the running total.
    p["wrong_total"] = int(p.get("wrong_total", 0)) + 1
    if p["tries"] >= core.PIN_TRIES or p["wrong_total"] >= PIN_LIFETIME_WRONG:
        g["burned_at"] = int(time.time())
        g["reasons"] = ["pin-tries"]
        g["session"] = None
        p.pop("k2", None)
        p.pop("verifier", None)
        _ix_drop(g.get("th", ""))
        return False, True
    return False, False


def _pin_refused(a, g, burned: bool) -> JSONResponse:
    if burned:
        _alert(a, g, "was burned: too many wrong PINs (%d in a row, %d in all)"
               % (g["pin"].get("tries", 0), g["pin"].get("wrong_total", 0)))
        return _err(410, "Too many wrong PINs", state="pin-burned")
    _alert(a, g, "got a wrong PIN (%d of %d tries; %d wrong in all, %d burns it)"
           % (g["pin"]["tries"], core.PIN_TRIES, g["pin"].get("wrong_total", 0), PIN_LIFETIME_WRONG))
    return _err(403, "That PIN doesn't match.", state="bad-pin", tries_left=core.PIN_TRIES - g["pin"]["tries"])


def _claim_locked(a: dict, g: dict, now: int):
    """With _alock: start one view (a new session; a once link is spent here). Returns (sid, view_code)."""
    sid = secrets.token_urlsafe(16)
    code = secrets.token_urlsafe(16)[:6]
    g["session"] = {"sh": _sha(sid), "at": now, "items": [i["id"] for i in _view_items(a, g)], "fetched": [],
                    "code": code}
    g["views"] = int(g.get("views", 0)) + 1
    g["last_viewed"] = now
    g["last_used"] = now
    if g["kind"] == "once":
        g["opened_at"] = now
    return sid, code


@router.post("/api/a/{ref}/open")
async def grant_open(ref: str, request: Request):
    """Start a view: proof, PIN (when set), then one session. Answers the album's wraps and item list (CURRENT
    content), the session id for the item fetches, and K2 for a PIN link (in the body)."""
    s = _member(request, ref)
    if s:                                            # the stream member: the session /stream made, handed over once
        with _alock:
            if s.get("used"):
                return _gone()
            s["used"] = True
            a = read_album(s["aid"])
            g = _grant(a, s["gid"]) if a else None
            if not g or g.get("revoked_at") or g.get("burned_at") or not g.get("session") \
                    or not hmac.compare_digest(g["session"]["sh"], _sha(s["sid"])):
                return _gone()
        out = _session_out(a, g, s["sid"], s["view_code"], s.pop("k2", b""))
        return out
    a, g = _by_token(ref)
    now = int(time.time())
    if not g or not _live(g, now):
        return _gone()
    if not _proof_ok(g, request):
        return _err(403, "The key doesn't match.", state="bad-key")
    if _streamy(a, g):
        return _err(403, "This album plays only as a stream.", state="stream-only")
    slow = _guest_slow(g, request)
    if slow:
        return slow
    got, ip = "", ""
    if g.get("pin"):
        got = await core.pin_of(request)
        ip, bad = core.pin_pre(request, got)
        if bad:
            return bad
    k2 = b""
    with _alock:
        a = read_album(a["id"])
        g = _grant(a, g["id"]) if a else None
        if not g or not _live(g, now):
            return _gone()
        if g.get("pin"):
            ok, burned = _pin_check_locked(a, g, got, ip)
            if not ok:
                write_album(a)
                return _pin_refused(a, g, burned)
            k2 = core._unb64u(g["pin"].get("k2") or "")
        if a.get("managed") and not _view_items(a, g):
            return _gone()
        sid, code = _claim_locked(a, g, now)
        write_album(a)
    _say("open %s/%s views=%d" % (a["id"][:6], g["id"][:6], g["views"]))
    if a.get("managed"):
        core_managed.opened_alerts(a, g, code)
        return _session_out(a, g, sid, code, k2)
    _alert(a, g, "was opened (%s, view %d, code %s)" % ({"once": "one-time", "open": "until revoked",
                                                         "until": "shareable" if a.get("share") else "until a date"}[g["kind"]], g["views"], code))
    return _session_out(a, g, sid, code, k2)


def _session_of(a: dict, g: dict, request: Request):
    """The grant's live session if X-Abyss-Session matches it and it is not past SESSION_TTL."""
    sess = g.get("session")
    sid = (request.headers.get("x-abyss-session") or "").strip()
    if not sess or not ID_RE.match(sid) or time.time() - sess["at"] > SESSION_TTL:
        return None
    return sess if hmac.compare_digest(sess["sh"], _sha(sid)) else None


def _resolve(ref: str, request: Request):
    """(album, grant, member alias or None) for the view routes: a member by alias, anyone else by token."""
    s = _member(request, ref)
    if s:
        a = read_album(s["aid"])
        return a, (_grant(a, s["gid"]) if a else None), s
    a, g = _by_token(ref)
    return a, g, None


@router.get("/api/a/{ref}/item/{iid}")
async def grant_item(ref: str, iid: str, request: Request):
    """One item's ciphertext for the current view: the session must match, the item must still be in the album and
    in this view's list, each item once per view. Stream albums: only the member gets ciphertext."""
    a, g, member = _resolve(ref, request)
    if not g or g.get("revoked_at") or g.get("burned_at") or not ID_RE.match(iid):
        return _gone()
    if not member and not _proof_ok(g, request):
        return _err(403, "The key doesn't match.", state="bad-key")
    if _streamy(a, g) and not member:
        return _err(403, "This album plays only as a stream.", state="stream-only")
    slow = None if member else _guest_slow(g, request)
    if slow:
        return slow
    if a.get("managed") and g.get("mode") == "download" and not member:
        # A managed Download link delivers ONLY through POST /download, which counts every delivery (managed.py).
        return _err(403, "Use Download on this link.", state="download-only")
    with _alock:
        a = read_album(a["id"])
        g = _grant(a, g["id"]) if a else None
        if not g or g.get("revoked_at") or g.get("burned_at"):
            return _gone()
        # a share link past its end date, or any "until" link past it (audit 2026-11-24 #26): nothing more
        if (a.get("share") and not _live(g, time.time())) or (g["kind"] == "until" and time.time() >= g.get("until", 0)):
            return _gone()
        sess = _session_of(a, g, request)
        if not sess or iid not in sess["items"] or iid in sess["fetched"] or not _item(a, iid):
            return _gone()
        sess["fetched"].append(iid)
        if a.get("managed"):                            # "which version each link last delivered"
            g["last_version"] = int((_item(a, iid) or {}).get("n", 0))
            g["last_used"] = int(time.time())
        write_album(a)
    return _send_blob(_ipath(a["id"], iid))


def _end_view_locked(a: dict, g: dict, reason: str, done: bool) -> str:
    """With _alock: end the current view. A once link burns (reason "viewed" when it played to the end); an open or
    until link only loses this session (a hint is recorded). Returns what happened, for the alert."""
    g["session"] = None
    if g["kind"] == "once":
        if g.get("burned_at"):
            return ""
        g["burned_at"] = int(time.time())
        g["reasons"] = ["viewed" if done else reason]
        if g.get("pin"):
            g["pin"].pop("k2", None)
            g["pin"].pop("verifier", None)
        _ix_drop(g.get("th", ""))
        return "was burned: " + ("viewed to the end" if done else reason)
    if not done:
        rs = g.setdefault("reasons", [])
        rs.append(reason)
        del rs[:-MAX_REASONS]
        return "view ended by a hint: " + reason
    return ""


@router.post("/api/a/{ref}/burn")
async def grant_burn(ref: str, request: Request):
    """The viewer saw a capture hint. Proof (or the member) required, and the view's session (or, for a stream
    album, the proof alone: the recipient's page never holds the session)."""
    a, g, member = _resolve(ref, request)
    if not g or g.get("revoked_at") or g.get("burned_at"):
        return {"burned": True, "already": True}
    if not member and not _proof_ok(g, request):
        return _err(403, "The key doesn't match.", state="bad-key")
    reason = re.sub(r"[^a-z0-9_-]", "", (request.query_params.get("reason") or "hint").lower())[:24] or "hint"
    with _alock:
        a = read_album(a["id"])
        g = _grant(a, g["id"]) if a else None
        if not g or g.get("burned_at") or g.get("revoked_at"):
            return {"burned": True, "already": True}
        if not (member or _streamy(a, g) or _session_of(a, g, request)):
            return {"burned": False, "already": True}       # no view running: nothing to end
        what = _end_view_locked(a, g, reason, False)
        write_album(a)
    _end_aliases(a["id"], g["id"])
    if what:
        _say("hint %s/%s %s" % (a["id"][:6], g["id"][:6], reason))
        _alert(a, g, what)
    return {"burned": g["kind"] == "once"}


@router.post("/api/a/{ref}/passed")
async def grant_passed(ref: str, request: Request):
    """done=1: the last item ended quietly. A once link burns here ("viewed"); others just end the view."""
    a, g, member = _resolve(ref, request)
    if not g or g.get("revoked_at") or g.get("burned_at"):
        return {"ok": True, "already": True}
    if not member and not _proof_ok(g, request):
        return _err(403, "The key doesn't match.", state="bad-key")
    if request.query_params.get("done") != "1":
        return {"ok": True}
    with _alock:
        a = read_album(a["id"])
        g = _grant(a, g["id"]) if a else None
        if not g or g.get("burned_at") or g.get("revoked_at"):
            return {"ok": True, "already": True}
        if not (member or _streamy(a, g) or _session_of(a, g, request)):
            return {"ok": True, "already": True}
        what = _end_view_locked(a, g, "viewed", True)
        write_album(a)
    _end_aliases(a["id"], g["id"])
    if what:
        _alert(a, g, what)
    return {"ok": True}


# ------------------------------------------------------------------ Stream only albums (abyss-rb members)
def _end_aliases(aid: str, gid: str | None) -> None:
    """Forget the stream aliases of a grant (or a whole album); the member session ends through app.rb_end_item."""
    for k, s in list(_aliases.items()):
        if s["aid"] == aid and (gid is None or s["gid"] == gid):
            _aliases.pop(k, None)
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                # A thread (the sweep): hand the end to the loop thread, because core._rb_sessions is not
                # thread-safe. No lock risk: rb_ended returns at once since the alias is already popped above.
                # Tested 2026-11-27 (test_t1034.py): sweep thread ends the stream with "album-end" at once.
                if _LOOP is not None and not _LOOP.is_closed():
                    _LOOP.call_soon_threadsafe(_spawn_end, k)
                continue                               # no loop saved (no alias was ever made): nothing to end
            _spawn_end(k)


def _spawn_end(k: str) -> None:
    """Start core.rb_end_item(k, "album-end") as a task on the running loop, kept referenced in core._rb_bg."""
    task = asyncio.get_running_loop().create_task(core.rb_end_item(k, "album-end"))
    core._rb_bg.add(task)
    task.add_done_callback(core._rb_bg.discard)


def rb_ended(oid: str, why: str) -> None:
    """app.rb_end calls this for every ended stream: an album alias's view ends with it (a once link burns)."""
    s = _aliases.pop(oid, None)
    if not s:
        return
    with _alock:
        a = read_album(s["aid"])
        g = _grant(a, s["gid"]) if a else None
        if not g or not g.get("session") or not hmac.compare_digest(g["session"]["sh"], _sha(s["sid"])):
            return
        what = _end_view_locked(a, g, "stream-" + re.sub(r"[^a-z-]", "", why)[:16], why == "done")
        write_album(a)
    if what:
        _alert(a, g, what)


@router.post("/api/a/{ref}/stream")
async def grant_stream(ref: str, request: Request):
    """Stream only albums: {k: K1, w, h, pin?} + proof. The view starts on a free member with a 22-character alias
    (the member opens /v/<alias>?rb=..#k=K1, which serves the album viewer); K2 reaches only the member."""
    if not (core.RB_SECRET and len(core.RB_SECRET) >= 32 and core.RB_NET):
        return _err(503, "Stream only is not set up here.")
    a, g = _by_token(ref)
    now = int(time.time())
    if not g or not _live(g, now):
        return _gone()
    if not _streamy(a, g):
        return _err(400, "This album is not stream only.")
    if any(i["type"] not in ("image", "video") for i in _view_items(a, g)) or not _view_items(a, g):
        return _err(400, "Stream only shows photos and videos.")
    slow = _guest_slow(g, request)
    if slow:
        return slow
    if not _proof_ok(g, request):
        return _err(403, "The key doesn't match.", state="bad-key")
    j = await _json(request)
    if j is None:
        return _err(400, "bad request")
    key = str(j.get("k") or "")
    if not core.KEY_RE.match(key):
        return _err(400, "bad key")
    k2 = b""
    if g.get("pin"):
        got = str(j.get("pin") or "").lower()
        got = got if HEX64.match(got) else ""
        ip, bad = core.pin_pre(request, got)
        if bad:
            return bad
        with _alock:
            a = read_album(a["id"])
            g = _grant(a, g["id"]) if a else None
            if not g or not _live(g, now):
                return _gone()
            ok, burned = _pin_check_locked(a, g, got, ip)
            write_album(a)
        if not ok:
            return _pin_refused(a, g, burned)
        k2 = core._unb64u(g["pin"].get("k2") or "")
    try:
        w = max(320, min(1280, int(j.get("w") or 800)))
        h = max(320, min(1280, int(j.get("h") or 600)))
    except (TypeError, ValueError):
        w, h = 800, 600
    busy = _err(503, "All stream viewers are busy. Try again in a minute.", state="busy")
    async with core._rb_lock:
        hosts = await asyncio.to_thread(core.rb_members)
        free = []
        for host in hosts:
            code, st = await core.rb_call(host, "/state", timeout=2.0)
            if code == 200 and st.get("state") == "idle":
                free.append(host)
        if not free:
            return busy
        with _alock:                                   # claim BEFORE the member starts (it asks within a second)
            a = read_album(a["id"])
            g = _grant(a, g["id"]) if a else None
            if not g or not _live(g, now):
                return _gone()
            sid, code = _claim_locked(a, g, now)
            write_album(a)
        global _LOOP
        _LOOP = asyncio.get_running_loop()             # T1034: lets the sweep thread end this stream
        alias = secrets.token_urlsafe(16)
        rb = secrets.token_urlsafe(32)
        _aliases[alias] = {"aid": a["id"], "gid": g["id"], "sid": sid, "rb_hash": _sha(rb), "k2": k2,
                           "view_code": code, "expires": time.time() + core.RB_CAP, "used": False}
        started = None
        for host in free:
            c2, out = await core.rb_call(host, "/start", {"id": alias, "key": key, "rb": rb, "w": w, "h": h},
                                         timeout=20.0)
            if c2 == 200 and out.get("ws_user") and out.get("ws_pass"):
                started = (host, out)
                break
        key = ""
        if not started:                                # nothing shown: undo (a once link is NOT spent)
            _aliases.pop(alias, None)
            with _alock:
                a = read_album(a["id"])
                g = _grant(a, g["id"]) if a else None
                if g:
                    g["session"] = None
                    g["views"] = max(0, int(g.get("views", 1)) - 1)
                    if g["kind"] == "once":
                        g["opened_at"] = None
                    write_album(a)
            return busy
    host, out = started
    cookie = secrets.token_urlsafe(32)
    t = time.time()
    s = {"oid": alias, "host": host, "ws_port": int(out.get("ws_port") or 6080),
         "ws_auth": base64.b64encode(("%s:%s" % (out["ws_user"], out["ws_pass"])).encode()).decode(),
         "cookie_hash": _sha(cookie), "used": False, "started": t, "expires": t + core.RB_CAP, "sockets": []}
    core._rb_sessions[s["cookie_hash"]] = s
    _say("stream %s/%s" % (a["id"][:6], g["id"][:6]))
    _alert(a, g, "was opened as a stream (view %d, code %s)" % (g["views"], code))
    resp = JSONResponse({"ws": "/rb/ws", "cap": core.RB_CAP, "view_code": code})
    secure = (core.PUBLIC_URL or str(request.base_url)).startswith("https:")
    resp.set_cookie(core.RB_COOKIE, cookie, max_age=core.RB_CAP, path="/rb/", httponly=True, samesite="strict",
                    secure=secure)
    return resp


# ------------------------------------------------------------------ sweep (called by app._sweeper)
def _drop_dir(aid: str) -> None:
    """Remove a record's folder: only known file names inside a validated id's folder (no recursive delete)."""
    if not ID_RE.match(aid or ""):
        return
    with contextlib.suppress(OSError):
        for n in os.listdir(_adir(aid)):
            if n.startswith(("i-", "album.json")):
                with contextlib.suppress(OSError):
                    os.remove(os.path.join(_adir(aid), n))
    with contextlib.suppress(OSError):
        os.rmdir(_adir(aid))


def _share_sweep_locked(a: dict, now: float, out: dict) -> str:
    """With _alock, for a share: at its end date (the latest end date of its links) the ciphertext is DELETED, every
    session and index file goes, and the record stays 7 days for Jason's list ("ended"). A share that never got a
    link within an hour (a create that died half way) goes at once. Returns "ended", "drop" or ""."""
    ends = int(a.get("ends_at") or 0)
    if a.get("ended_at"):
        return "drop" if now - a["ended_at"] > core.KEEP_RECORD else ""
    if a.get("no_end"):                                   # a "No end date" link: only Jason's Delete ends it
        return ""
    if not ends and now - a.get("created_at", now) > 3600:
        for g in a["grants"]:
            _ix_drop(g.get("th", ""))
        return "drop"
    if not ends or now < ends:
        return ""
    for i in a["items"]:
        with contextlib.suppress(OSError):
            os.remove(_ipath(a["id"], i["id"]))
    for g in a["grants"]:
        _ix_drop(g.get("th", ""))
        g["session"] = None
        if g.get("pin"):
            g["pin"].pop("k2", None)
            g["pin"].pop("verifier", None)
    _end_aliases(a["id"], None)
    a["items_ended"] = [{"type": i["type"], "size": i["size"]} for i in a["items"]]
    a["items"] = []
    a["ended_at"] = int(now)
    out["shares_ended"] += 1
    _say("share ended %s (ciphertext deleted)" % a["id"][:6])
    return "ended"



def sweep(now: float | None = None) -> dict:
    """Views past SESSION_TTL end (a once link that never reported burns: "timeout"); link index files of dead links
    go; upload leftovers older than 1 h go. Never deletes an album or a live link."""
    now = time.time() if now is None else now
    out = {"timeouts": 0, "index": 0, "parts": 0, "shares_ended": 0, "shares_gone": 0, "versions_returned": 0}
    try:
        names = os.listdir(ALBUMS)
    except OSError:
        return out
    for aid in names:
        if not ID_RE.match(aid):
            continue
        with contextlib.suppress(OSError):
            for n in os.listdir(_adir(aid)):
                p = os.path.join(_adir(aid), n)
                if (".part-" in n or ".tmp-" in n) and now - os.path.getmtime(p) > 3600:
                    with contextlib.suppress(OSError):
                        os.remove(p)
                        out["parts"] += 1
        alerts = []
        with _alock:
            a = read_album(aid)
            if not a:
                continue
            changed = False
            for g in a["grants"]:
                sess = g.get("session")
                if sess and now - sess["at"] > SESSION_TTL:
                    what = _end_view_locked(a, g, "timeout", False)
                    changed = True
                    out["timeouts"] += 1
                    if what and g["kind"] == "once":
                        alerts.append((g, what))
                if not _live(g, now) and not g.get("session") and g.get("th") and \
                        os.path.exists(os.path.join(GRANT_IX, g["th"])):
                    _ix_drop(g["th"])
                    out["index"] += 1
            if a.get("managed"):
                changed = core_managed.sweep_locked(a, now, out) or changed
            if a.get("share"):
                gone = _share_sweep_locked(a, now, out)
                changed = changed or gone == "ended"
                if gone == "drop":
                    _drop_dir(aid)
                    out["shares_gone"] += 1
                    continue
            if changed:
                write_album(a)
        for g, what in alerts:
            _alert(a, g, what)
    for k, s in list(_aliases.items()):
        if now > s["expires"]:
            _aliases.pop(k, None)
    return out
