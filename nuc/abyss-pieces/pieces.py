"""pieces.py - Abyss uploads in pieces, each request under Cloudflare's 100 MB cap (T1084, autopilot 2026-11-29).

WHY: since 2026-11-28 every example.com name goes through the Cloudflare Tunnel, and Cloudflare Free refuses any
single request body over 100 MB. POST /api/items takes up to ABYSS_MAX_MB (200) in one body, so a big video failed
on the .com. This module adds a second door for the SAME item: the browser sends the body (PIN head + ciphertext,
byte for byte what it would POST to /api/items) in pieces of at most PIECE bytes, then asks to finish. Finish calls
app.finish_item, the tail create() uses, so both doors run the same checks (one pipeline, two doors; the same rule
as intake/resumable.py, whose protocol this copies). Small uploads keep the one-request path (send.js decides).

    POST /api/up/start           header X-Abyss-Meta (as /api/items), JSON {"total": N[, "target": "item"]}
                                 or target share|album|managed + "aid", header = that route's item meta
                                 (T1084 step 3; finish then answers {"id"} like put_item)
                                 -> {"id", "offset": 0, "piece"}          (the hourly limit is counted HERE, once)
    GET  /api/up/{id}            -> {"offset", "total", "done"}           (resume after a dropped signal)
    PUT  /api/up/{id}?offset=N   raw bytes, at most PIECE; optional X-Piece-Sha256 -> {"offset": N + len}
    POST /api/up/{id}/finish     -> exactly what POST /api/items returns; a second finish returns the same answer
    POST /api/up/{id}/cancel     -> {"ok": true}

SIX ANSWERS (backend-design:design, full text ~/nuc-homelab/todo-code/T1084.md)
  1 Context: admin HTTP routes in the one-process Abyss app; the only caller is Jason's /new page, which retries.
  2 Data: DATA/uploads/<id>.json (mode 600: by, target, parsed meta, total, received, head_need, head hex, created,
    result) + DATA/uploads/<id>.part (ciphertext only; the PIN head never touches the .part, like create()).
    Invariant: received <= total <= limit + head; finish only when received == total.
  3 Failures: a piece is all or nothing: any error mid-piece (disconnect, bad hash, too big, disk) truncates the
    .part back to where the piece began, so GET offset is always the truth. 409 wrong offset (answer carries the
    real one), 409 busy (a second tab), 413 piece or total too big, 422 hash mismatch, 507/503 disk (app.upload_failed).
  4 Who may: app.gate checks /api/up* once (UP_ADMIN_RE) and every handler again; the id (128 random bits) is bound
    to the admin email: another admin gets 404, as if it did not exist.
  5 Replays: offset-based, so a resent piece is a 409 with the offset, never a double write; finish twice = the
    stored result (no second item, no second short link); the rate limit counts at start only.
  6 Seeing it: one print line per start / finish / cancel / sweep drop (id[:6], sizes); never meta, PIN, head or link.

CLEANUP: sweep() (called by app._sweeper every SWEEP_EVERY s) removes an upload whose files have not changed for
STALE seconds. Every piece rewrites the .json, so a slow upload stays alive as long as one piece lands per hour.
NOT app.sweep's job: app.sweep drops item folders by the FOLDER mtime, which a write inside a file does not change
(found while reading app.sweep for this module), so piece uploads deliberately live outside the item folders.

TESTED: test_pieces.py in the test image (docker build --target test; see that file for the checks and results).
"""
import contextlib
import copy
import hashlib
import json
import os
import re
import secrets
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import app as core                       # app.py imports this module at its END, so every helper below exists
import album                             # T1084 step 3: item_check / item_commit for share, album, managed

router = APIRouter()

UP = os.path.join(core.DATA, "uploads")
PIECE = int(os.environ.get("ABYSS_PIECE_MB", "32")) * 1048576   # 32 MB: well under 100 MB, 7 pieces for 200 MB
STALE = 3600
HEX64 = re.compile(r"^[0-9a-f]{64}$")
KINDS = {"share": True, "album": False, "managed": "managed"}   # target -> album.py's share argument
_busy: set = set()                       # ids with a piece or finish in flight (one event loop: no await between
                                         # the check and the add, so this is race-free in the one uvicorn process)


class _Refuse(Exception):
    """A piece that must be undone, with the answer to give."""
    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code, self.msg = code, msg


def _paths(uid: str):
    return os.path.join(UP, uid + ".json"), os.path.join(UP, uid + ".part")


def _load(uid: str, me: str):
    """The upload session if it exists AND belongs to `me`, else None (another admin's id looks like no id)."""
    if not core.ID_RE.match(uid or ""):
        return None
    try:
        with open(_paths(uid)[0]) as f:
            s = json.load(f)
    except (OSError, ValueError):
        return None
    return s if isinstance(s, dict) and s.get("by") == me else None


def _save(uid: str, s: dict) -> None:
    """Atomic, mode 600 (the session holds the PIN head of a PIN item until finish, like app.write_meta)."""
    jp = _paths(uid)[0]
    tmp = jp + ".tmp-" + secrets.token_hex(6)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(s, f)
    os.replace(tmp, jp)


def _drop(uid: str) -> None:
    """Remove one upload's files (literal names built from a validated id; never a folder)."""
    jp, pp = _paths(uid)
    for p in (jp, pp):
        core._unlink(p)


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


@router.post("/api/up/start")
async def start(request: Request):
    me = core.admin(request)
    if not me:
        return core.err(403, "Only Jason can make Abyss links.")
    if not core.json_type(request):
        return core.err(400, "send JSON")
    try:
        body = await request.json()
        assert isinstance(body, dict)
    except (ValueError, AssertionError):
        return core.err(400, "send JSON")
    total, target, raw = _int(body.get("total")), body.get("target", "item"), request.headers.get("x-abyss-meta", "")
    now = time.time()
    aid = ""
    if target == "item":                                # a one-time link: POST /api/items rules
        meta, why = core._parse_meta(raw)
        if not meta:
            return core.err(400, why)
        head_need = core.PIN_HEAD if meta["pin"] else 0
        limit = core.MAX_BYTES + core.PART_OVERHEAD * len(meta["parts"] or [0])
        if total is None or total < head_need + core.PART_OVERHEAD + 1:
            return core.err(400, "empty upload")
        if total > limit + head_need:
            return core.err(413, "Too big: %d MB at most." % (core.MAX_BYTES // 1048576))
        refused = core.rate_ok(me, now)                 # counted once per upload, never per piece
        if refused:
            return refused
    elif target in KINDS:                               # T1084 step 3: share / album / managed item, album.py rules
        aid = str(body.get("aid") or "")
        _, a = album._mine(request, aid, KINDS[target]) if album.ID_RE.match(aid) else (me, None)
        if not a:
            return album._err(404, "No such album.")
        meta, refused = album.item_check(a, KINDS[target], raw)
        if refused:
            return refused
        if total != meta["size"]:                       # the body IS the ciphertext: no PIN head on these
            return core.err(400, "total must equal the item size")
        head_need = 0                                   # no rate limit here: put_item has none either
    else:
        return core.err(400, "target: item, share, album or managed")
    os.makedirs(UP, mode=0o700, exist_ok=True)
    uid = secrets.token_urlsafe(16)
    while os.path.exists(_paths(uid)[0]) or os.path.exists(_paths(uid)[1]):
        uid = secrets.token_urlsafe(16)
    try:
        os.close(os.open(_paths(uid)[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        _save(uid, {"by": me, "target": target, "aid": aid, "meta": meta, "total": total, "received": 0,
                    "head_need": head_need, "head": "", "created": int(now), "result": None})
    except OSError as e:
        _drop(uid)
        return core.upload_failed(e, "pieces")
    print("abyss pieces start %s %s total=%d" % (uid[:6], target, total), flush=True)
    return {"id": uid, "offset": 0, "piece": PIECE}


@router.get("/api/up/{uid}")
async def status(uid: str, request: Request):
    s = _load(uid, core.admin(request))
    if not s:
        return core.err(404, "No such upload.")
    return {"offset": s["received"], "total": s["total"], "done": bool(s.get("result"))}


@router.put("/api/up/{uid}")
async def put(uid: str, request: Request):
    me = core.admin(request)
    if not me:
        return core.err(403, "Only Jason can make Abyss links.")
    s = _load(uid, me)
    if not s:
        return core.err(404, "No such upload.")
    if s.get("result"):
        return core.err(409, "This upload is already finished.", offset=s["received"])
    try:
        offset = int(request.query_params.get("offset", ""))
    except ValueError:
        return core.err(400, "offset must be a number")
    if uid in _busy:
        return core.err(409, "Another piece of this upload is still on its way.", offset=s["received"])
    if offset != s["received"]:
        return core.err(409, "Wrong offset.", offset=s["received"])
    want = (request.headers.get("x-piece-sha256") or "").strip().lower()
    if want and not HEX64.match(want):
        return core.err(400, "X-Piece-Sha256 must be 64 hex characters")
    _busy.add(uid)
    try:
        return await _put(uid, s, request, want)
    finally:
        _busy.discard(uid)


async def _put(uid: str, s: dict, request: Request, want: str):
    """Write one piece; all or nothing (see CLEANUP / failures in the module text)."""
    pp = _paths(uid)[1]
    head = bytes.fromhex(s["head"])
    n = 0
    h = hashlib.sha256()
    try:
        with open(pp, "r+b") as f:
            old = f.seek(0, os.SEEK_END)                 # ciphertext bytes so far (the head is not in the file)
            try:
                async for chunk in request.stream():
                    if not chunk:
                        continue
                    n += len(chunk)
                    if n > PIECE:
                        raise _Refuse(413, "A piece is %d MB at most." % (PIECE // 1048576))
                    if s["received"] + n > s["total"]:
                        raise _Refuse(413, "More bytes than the upload said it would send.")
                    h.update(chunk)
                    if len(head) < s["head_need"]:      # the PIN head stays in the session, never in the .part
                        take = s["head_need"] - len(head)
                        head, chunk = head + chunk[:take], chunk[take:]
                    if chunk:
                        f.write(chunk)
                if n == 0:
                    raise _Refuse(400, "empty piece")
                if want and h.hexdigest() != want:
                    raise _Refuse(422, "The piece arrived damaged. Send it again.")
                f.flush()
            except BaseException:
                f.truncate(old)                         # undo the half piece: GET offset stays the truth
                raise
    except _Refuse as r:
        return core.err(r.code, r.msg, offset=s["received"])
    except Exception as e:                              # disconnect 400, disk full 507, other disk error 503
        r = core.upload_failed(e, "pieces")
        return r
    s["received"] += n
    s["head"] = head.hex()
    _save(uid, s)
    return {"offset": s["received"]}


@router.post("/api/up/{uid}/finish")
async def finish(uid: str, request: Request):
    me = core.admin(request)
    if not me:
        return core.err(403, "Only Jason can make Abyss links.")
    s = _load(uid, me)
    if not s:
        return core.err(404, "No such upload.")
    if s.get("result"):                                 # finish twice: the same answer, no second item
        return s["result"]
    if uid in _busy:
        return core.err(409, "A piece of this upload is still on its way.", offset=s["received"])
    if s["received"] != s["total"]:
        return core.err(409, "Not all pieces have arrived.", offset=s["received"])
    _busy.add(uid)
    try:
        if s.get("target", "item") == "item":
            out = await _finish_item(uid, s, request, me)
        else:
            out = _finish_album(uid, s, request, me)
        if isinstance(out, JSONResponse):               # refused: the .part is gone (finish_item / item_commit)
            core._unlink(_paths(uid)[0])
            print("abyss pieces refused %s at finish (%d)" % (uid[:6], out.status_code), flush=True)
            return out
        s.update({"result": out, "head": ""})           # the head now lives only in the item's meta (mode 600)
        _save(uid, s)
        print("abyss pieces finish %s size=%d" % (uid[:6], s["total"]), flush=True)
        return out
    finally:
        _busy.discard(uid)


async def _finish_item(uid: str, s: dict, request: Request, me: str):
    """A one-time link: app.finish_item, the same tail POST /api/items runs."""
    oid = secrets.token_urlsafe(16)
    while os.path.exists(core.item_dir(oid)):
        oid = secrets.token_urlsafe(16)
    os.makedirs(core.item_dir(oid), mode=0o700)
    return await core.finish_item(request, me, copy.deepcopy(s["meta"]), oid, _paths(uid)[1],
                                  s["total"] - s["head_need"], bytes.fromhex(s["head"]), time.time())


def _finish_album(uid: str, s: dict, request: Request, me: str):
    """A share / album / managed item: album.item_check again (the album may have filled up, ended or gone since
    start), then album.item_commit moves the .part in under the album lock. Answers {"id"} like put_item's 201."""
    kind = KINDS[s["target"]]
    _, a = album._mine(request, s["aid"], kind)
    refused = album._err(404, "No such album.") if not a else album.item_check(a, kind, json.dumps(s["meta"]))[1]
    if refused:
        core._unlink(_paths(uid)[1])
        return refused
    out = album.item_commit(s["aid"], me, kind, s["meta"], _paths(uid)[1])
    if out.status_code != 201:
        return out
    return {"id": s["meta"]["id"]}


@router.post("/api/up/{uid}/cancel")
async def cancel(uid: str, request: Request):
    me = core.admin(request)
    if not me:
        return core.err(403, "Only Jason can make Abyss links.")
    if not _load(uid, me):
        return core.err(404, "No such upload.")
    if uid in _busy:
        return core.err(409, "A piece of this upload is still on its way.")
    _drop(uid)
    print("abyss pieces cancel %s" % uid[:6], flush=True)
    return {"ok": True}


def sweep(now: float | None = None) -> dict:
    """Drop uploads whose files have not changed for STALE seconds (also finished ones: their stored answer for a
    second finish is only needed for a little while). Skips ids in flight. Never raises on a vanished file."""
    now = time.time() if now is None else now
    out = {"parts": 0}
    try:
        names = os.listdir(UP)
    except OSError:
        return out
    seen: dict = {}
    for n in names:
        uid = n.split(".", 1)[0]
        if not core.ID_RE.match(uid):
            continue
        with contextlib.suppress(OSError):
            seen[uid] = max(seen.get(uid, 0), os.path.getmtime(os.path.join(UP, n)))
    for uid, mt in seen.items():
        if uid in _busy or now - mt <= STALE:
            continue
        for n in names:                                  # .json, .part and any leftover .json.tmp-*
            if n.split(".", 1)[0] == uid:
                core._unlink(os.path.join(UP, n))
        out["parts"] += 1
        print("abyss pieces sweep %s" % uid[:6], flush=True)
    return out
