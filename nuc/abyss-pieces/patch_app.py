#!/usr/bin/env python3
"""patch_app.py - T1084 build step 1 (autopilot 2026-11-29): make app.py ready for pieces.py.

Run on the NUC against a SANDBOX copy only:  python3 patch_app.py ~/sandbox/abyss-pieces/app.py
Changes (each one exact-match; the script stops and writes nothing if any anchor is missing):
  1 create()'s hourly limit -> rate_ok(me, now), shared with pieces.start (counted once per upload).
  2 create()'s tail (empty / PIN head / parts sum checks, os.replace, write_meta, Shlink) -> finish_item(),
    shared with pieces.finish, so the piece door runs the SAME checks as the one-request door.
  3 /api/up admin check in gate(), like /api/share.
  4 _sweeper also runs pieces.sweep; pieces.router included at the end.
"""
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8").read()

OLD_RATE = '''    now = time.time()
    with _lock:
        times = [t for t in _sent.get(me, []) if now - t < 3600]
        if len(times) >= PER_HOUR:
            _sent[me] = times
            return err(429, "That's %d in one hour. Try again later." % PER_HOUR)
        times.append(now)
        _sent[me] = times
    oid = secrets.token_urlsafe(16)'''
NEW_RATE = '''    now = time.time()
    refused = rate_ok(me, now)
    if refused:
        return refused
    oid = secrets.token_urlsafe(16)'''

OLD_TAIL = '''    if size < PART_OVERHEAD + 1:                            # iv + tag + at least one byte
        drop_item(oid)
        return err(400, "empty upload")
    if head_need:
        if len(head) != PIN_HEAD or head[:32] == bytes(32):
            drop_item(oid)
            return err(400, "The PIN part of the upload is missing. Try again.")
        meta["pin"].update({"k2": base64.urlsafe_b64encode(head[:32]).decode().rstrip("="),
                            "verifier": head[32:].hex()})
        head = b""
    if meta["parts"] is None:
        meta["parts"] = [{"type": meta["type"], "size": size}]
    elif size != sum(p["size"] for p in meta["parts"]):     # all parts or none: a short or long body is refused
        drop_item(oid)
        return err(400, "The upload doesn't match its parts. Try again.")
    meta["type"] = meta["parts"][0]["type"]
    os.replace(part, blob_path(oid))
    expires_at = now + meta["expiry_hours"] * 3600'''
NEW_TAIL = '''    return await finish_item(request, me, meta, oid, part, size, head, now)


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
    expires_at = now + meta["expiry_hours"] * 3600'''

OLD_GATE = '''    # Shareable links (share.py, 2026-11-24): every /api/share route is Jason's, checked here once (and per handler).
    if SHARE_ADMIN_RE.match(path) and not admin(request):'''
NEW_GATE = '''    # T1084 (2026-11-29): uploads in pieces (pieces.py) are Jason's too, checked here once (and per handler).
    if UP_ADMIN_RE.match(path) and not admin(request):
        return JSONResponse({"error": "Only Jason can make Abyss links."}, status_code=403)
    # Shareable links (share.py, 2026-11-24): every /api/share route is Jason's, checked here once (and per handler).
    if SHARE_ADMIN_RE.match(path) and not admin(request):'''

OLD_RE = '''SHARE_ADMIN_RE = re.compile(r"^/api/share(/.*)?$")'''
NEW_RE = '''SHARE_ADMIN_RE = re.compile(r"^/api/share(/.*)?$")
UP_ADMIN_RE = re.compile(r"^/api/up(/.*)?$")                     # T1084: pieces.py'''

OLD_SWEEP = '''            await asyncio.to_thread(album.sweep)'''
NEW_SWEEP = '''            await asyncio.to_thread(album.sweep)
            await asyncio.to_thread(pieces.sweep)       # T1084: piece uploads idle > 1 h'''

OLD_END = '''app.include_router(ownerpin.router)'''
NEW_END = '''app.include_router(ownerpin.router)
import pieces                   # noqa: E402  (T1084, 2026-11-29: big uploads in pieces under 100 MB; pieces.py)
app.include_router(pieces.router)'''

for old, new in ((OLD_RATE, NEW_RATE), (OLD_TAIL, NEW_TAIL), (OLD_GATE, NEW_GATE), (OLD_RE, NEW_RE),
                 (OLD_SWEEP, NEW_SWEEP), (OLD_END, NEW_END)):
    if src.count(old) != 1:
        sys.exit("anchor not found exactly once: " + old.splitlines()[0][:70])
    src = src.replace(old, new)
open(path, "w", encoding="utf-8").write(src)
print("patched", path)
