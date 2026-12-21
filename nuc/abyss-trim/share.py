"""share.py - Abyss SHAREABLE links for one item (/new "Link type: Shareable"), 2026-11-24 (to-do T0998).

Jason (11-24, plan functional-greeting-horizon step 4): besides the one-time link, a link that opens many times
until its END SHARE DATE (required, no "never"), with a Download button, an optional PIN, Revoke any time, the view
count and last view in his list on /new, and an email line per view. More links for the same item, each revocable
alone. The key stays in the #fragment; the server keeps only ciphertext; one-time links are unchanged.

REUSE, NOT A SECOND SYSTEM: a share is an album record (album.py) with "share": true and exactly one item. Its links
are album grants of kind "until"; the recipient routes (/a/<token>, /api/a/<token>/open|item|burn|passed|stream),
the PIN split key, the 5-wrong-tries lock, revoke, the session per view, the view count, the alert lines and the
sweep are album.py's own code. This module only adds Jason's /api/share/* routes (thin wrappers over album.put_item,
album.make_grant, album.revoke_grant, album.delete_record with share=True) and the share list for /new. Album routes
404 a share and share routes 404 an album (album._kind_ok).

SIX ANSWERS (backend-design:design, 2026-11-24)
  1 Context: HTTP routes in the Abyss FastAPI app (one uvicorn process). Callers: Jason's /new page (admin: Caddy
    SSO + admin_only + X-Abyss-Proxy; app.gate checks /api/share* once, each handler again) and the recipients'
    page /a/<token> (public; the URL is the credential), which is sview.html for a share (aview.html for a Stream
    only share). Browser callers that retry on their own; no queue, no third party.
  2 Data: albums/<sid>/album.json (mode 600, atomic replace) + albums/<sid>/i-<iid> (ciphertext) +
    album-grants/<sha256(token)>. Share = album fields + {share: true, owrap, okid, ends_at, ended_at?,
    settings {stream, hold: false, part_seconds: 5, download: not stream}}. ends_at = the latest end date of its
    links (moves only forward). Invariants: never a plaintext byte, an item key, K_share, a link key or a PIN on
    the server; at ends_at the sweep DELETES the ciphertext (items -> [] , ended_at set; the row stays 7 days for
    the list, then the folder goes); a link past its end date, revoked, or locked by 5 wrong PINs never opens again;
    a share with no link an hour after create goes (a create that died half way).
  3 Failures: 400 bad body (plain words), 403 not admin / bad key (proof) / PIN, 404 no such share (also another
    admin's, or an album), 409 id taken / the share already holds its file, 410 gone (unknown, revoked, locked,
    expired link: one answer) or share ended, 413 too big, 429 limits. {"error", "state"?}.
  4 Authorization: /api/share* admin-only in app.gate AND per handler (album._mine(share=True): admin + by == me +
    share). Recipient routes as for albums: token -> index -> grant, open proof on every call, session per view,
    each item once per view, Stream only shares never hand ciphertext to the recipient.
  5 Idempotence/concurrency: every album.json read-modify-write under album._alock with an atomic replace; client
    ids (sid, iid, gid; bound into AES-GCM additional data) must be new (409); revoke twice = 200 already; delete
    twice = 404 the second time (nothing left). The sweep takes the same lock.
  6 Observability: one print line per change (6-character id prefixes, never a token, key, PIN or email); alert
    lines "shared photo <sid6> link for <label> was opened (shareable, view N, code X)" per view, wrong PIN, lock,
    revoke (label masked like the items); /healthz unchanged.

CRYPTO (all in the browser: send.js makes it, sview.js / aview.js open it; formats checked by test_share.py)
  K_share   32 random bytes per share (it is the album key of album.py: same item, name and grant formats).
  name_ct   iv12 | AES-GCM(K_share, file name, aad "abyss-album/name/v1|<sid>") (the Download's file name).
  item      as album.py: K_item; blob = iv12 | AES-GCM(K_item, u16 mime len | mime | ORIGINAL file bytes, aad
            "abyss-album/item/v1|<sid>|<iid>") (no re-draw: Download gives the original byte for byte);
            wrap = iv12 | AES-GCM(K_share, K_item, aad "abyss-album/item-key/v1|<sid>|<iid>").
  link      as album.py grants: #k=K1; KEK = HKDF(K1 [|| K2], "abyss-album/grant-kek/v1"); gwrap; proof; PIN
            verifier PBKDF2-SHA256(PIN, salt, 600 000); K2 released only after a right PIN.
  owner     owrap = iv12 | AES-GCM(owner key, K_share, aad "abyss-share/owner/v1|<sid>"), owner key = a
            NON-EXTRACTABLE AES-GCM key in IndexedDB on the Abyss origin of the browser that made the share; okid
            names it (22 random characters). So Jason can make more links for the same item later, from that browser.
            The server cannot open owrap.
"""
from __future__ import annotations

import os
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import album

router = APIRouter()
MAX_SHARES = int(os.environ.get("ABYSS_SHARE_MAX", "500"))
SHARE_ROW_MAX = 100                                   # shares listed on /new (newest first)


def _row(a: dict, now: float) -> dict:
    """What /new shows about a share: never a token hash, proof, gwrap, K2 or PIN verifier (album._grant_row)."""
    items = a["items"] or a.get("items_ended") or [{}]
    return {"id": a["id"], "name_ct": a["name_ct"], "owrap": a.get("owrap", ""), "okid": a.get("okid", ""),
            "type": items[0].get("type"), "size": items[0].get("size"), "item": (a["items"] or [{}])[0].get("id"),
            "wrap": (a["items"] or [{}])[0].get("wrap"), "stream": bool(a["settings"].get("stream")),
            "download": bool(a["settings"].get("download")), "created_at": a["created_at"],
            "ends_at": a.get("ends_at"), "ended_at": a.get("ended_at"),
            "links": [album._grant_row(g, now) for g in reversed(a["grants"])]}


@router.get("/api/share/list")
async def list_shares(request: Request):
    me = album._me(request)
    if not me:
        return album._err(403, "Only Jason can make Abyss links.")
    now, out = time.time(), []
    try:
        names = os.listdir(album.ALBUMS)
    except OSError:
        names = []
    for aid in names:
        a = album.read_album(aid)
        if a and a.get("share") and a.get("by") == me:
            out.append(_row(a, now))
    out.sort(key=lambda r: r["created_at"], reverse=True)
    return {"shares": out[:SHARE_ROW_MAX]}


@router.post("/api/share/new")
async def new_share(request: Request):
    """{id, name_ct, owrap, okid, stream} -> 201. The file comes next (/item), then the first link (/grants)."""
    me = album._me(request)
    if not me:
        return album._err(403, "Only Jason can make Abyss links.")
    j = await album._json(request)
    if j is None:
        return album._err(400, "bad request")
    sid, okid, stream = str(j.get("id") or ""), str(j.get("okid") or ""), j.get("stream", False)
    if not album.ID_RE.match(sid):
        return album._err(400, "id: 22 base64url characters")
    if not album._name_ok(j.get("name_ct")):
        return album._err(400, "name_ct: the encrypted file name")
    if not album._b64d(j.get("owrap"), album.WRAP_LEN) or not album.ID_RE.match(okid):
        return album._err(400, "owrap (60 bytes) and okid (22 characters): this browser's owner wrap")
    if not isinstance(stream, bool):
        return album._err(400, "stream: true or false")
    now = int(time.time())
    with album._alock:
        os.makedirs(album.ALBUMS, mode=0o700, exist_ok=True)
        if album.count_records(True) >= MAX_SHARES:
            return album._err(429, "%d shares at most. Delete some first." % MAX_SHARES)
        try:
            os.mkdir(album._adir(sid), 0o700)
        except FileExistsError:
            return album._err(409, "That share id is taken. Try again.")
        album.write_album({"v": 1, "id": sid, "by": me, "share": True, "created_at": now, "name_ct": j["name_ct"],
                           "wraps": [], "rwrap": None, "owrap": j["owrap"], "okid": okid,
                           "settings": {"stream": stream, "hold": False, "part_seconds": 5, "download": not stream},
                           "items": [], "grants": [], "ends_at": None})
    album._say("share new %s%s" % (sid[:6], " stream" if stream else ""))
    return JSONResponse({"id": sid}, status_code=201)


@router.post("/api/share/{sid}/item")
async def share_item(sid: str, request: Request):
    """The one encrypted file (album.put_item: X-Abyss-Meta {id, type, size, wrap}, body = the ciphertext)."""
    return await album.put_item(sid, request, True)


@router.post("/api/share/{sid}/grants")
async def share_grant(sid: str, request: Request):
    """A new shareable link (album.make_grant, kind "until" only): answers the token once."""
    return await album.make_grant(sid, request, True)


@router.post("/api/share/{sid}/grants/{gid}/revoke")
async def share_revoke(sid: str, gid: str, request: Request):
    return await album.revoke_grant(sid, gid, request, True)


@router.delete("/api/share/{sid}")
async def share_delete(sid: str, request: Request):
    """The whole share now: every link, the ciphertext, the record."""
    return await album.delete_record(sid, request, True)
