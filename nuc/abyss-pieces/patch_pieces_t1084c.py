"""patch_pieces_t1084c.py - T1084 build-order step 3 (autopilot 2026-11-29 16:25): pieces.py also takes items for a
shareable link, an album or a managed named item (target share / album / managed + aid), using album.item_check
at start AND finish and album.item_commit at finish (see patch_album_t1084c.py), so a piece upload is refused by
exactly the rules a one-request POST /api/share/{sid}/item, /api/album/{aid}/items or /api/managed/{mid}/versions
would refuse it with. The one-time link target ("item") is unchanged.

Usage: python3 patch_pieces_t1084c.py <path to pieces.py>   (refuses if a block is not found exactly once)
"""
import sys

p = sys.argv[1]
src = open(p, encoding="utf-8").read()


def cut(text, a, b):
    """Replace from marker a (inclusive) to marker b (exclusive); both must occur exactly once."""
    if text.count(a) != 1 or text.count(b) != 1 or text.find(a) > text.find(b):
        sys.exit("marker not found exactly once: %r" % a[:40])
    return text[:text.find(a)], text[text.find(b):]


START_NEW = '''@router.post("/api/up/start")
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


'''

FINISH_NEW = '''@router.post("/api/up/{uid}/finish")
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


'''

a, b = cut(src, '@router.post("/api/up/start")', '@router.get("/api/up/{uid}")')
src = a + START_NEW + b
a, b = cut(src, '@router.post("/api/up/{uid}/finish")', '@router.post("/api/up/{uid}/cancel")')
src = a + FINISH_NEW + b
OLD_IMP = "import app as core                       # app.py imports this module at its END, so every helper below exists\n"
if src.count(OLD_IMP) != 1:
    sys.exit("import line not found")
src = src.replace(OLD_IMP, OLD_IMP + "import album                             # T1084 step 3: item_check / item_commit for share, album, managed\n")
OLD_HEX = 'HEX64 = re.compile(r"^[0-9a-f]{64}$")\n'
src = src.replace(OLD_HEX, OLD_HEX + 'KINDS = {"share": True, "album": False, "managed": "managed"}   # target -> album.py\'s share argument\n')
src = src.replace('    POST /api/up/start           header X-Abyss-Meta (as /api/items), JSON {"total": N[, "target": "item"]}\n',
                  '    POST /api/up/start           header X-Abyss-Meta (as /api/items), JSON {"total": N[, "target": "item"]}\n'
                  '                                 or target share|album|managed + "aid", header = that route\'s item meta\n'
                  '                                 (T1084 step 3; finish then answers {"id"} like put_item)\n')
open(p, "w", encoding="utf-8").write(src)
print("patched pieces.py: targets item, share, album, managed")
