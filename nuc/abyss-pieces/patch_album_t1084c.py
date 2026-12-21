"""patch_album_t1084c.py - T1084 build-order step 3 (autopilot 2026-11-29 16:20): split album.put_item into
item_check (the header + size + album rules) and item_commit (the locked move into the album), so pieces.py can
run the SAME checks for share / album / managed items it receives in pieces. put_item's behaviour is unchanged
(the old suites test_album / test_share / test_managed must still pass on the patched build).

Usage: python3 patch_album_t1084c.py <path to album.py>   (refuses if the old function text is not found once)
"""
import sys

p = sys.argv[1]
src = open(p, encoding="utf-8").read()
START = "async def put_item(aid: str, request: Request, share: bool):\n"
END = '    _say("item + %s/%s (%d bytes)" % (aid[:6], iid[:6], size))\n    return JSONResponse({"id": iid}, status_code=201)\n'
i = src.find(START)
j = src.find(END, i)
if i < 0 or j < 0 or src.count(START) != 1:
    sys.exit("put_item not found exactly once: nothing changed")
j += len(END)

NEW = '''def _put_rules(share):
    """(managed, max_items, full message) for put_item / item_check: a share holds 1, a managed item MAX_VERSIONS."""
    managed = share == "managed"
    max_items = 1 if share is True else core.MAX_VERSIONS if managed else MAX_ITEMS
    full = "A share holds one file. Make a new share for another." if share is True else \\
        "%d versions at most. Make a new named item." % core.MAX_VERSIONS if managed else \\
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
'''
open(p, "w", encoding="utf-8").write(src[:i] + NEW + src[j:])
print("patched put_item -> item_check + item_commit")
