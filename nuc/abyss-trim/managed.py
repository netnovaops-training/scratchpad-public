"""managed.py - Abyss MANAGED SHARES: named items, versions, per-link limits, Guest links and loans, 2026-11-24.

Jason (11-24): "Build managed share links", library-lending style. Admin page /shares (Caddy SSO + admin_only + the
X-Abyss-Proxy secret; app.gate checks /shares and /api/managed* once, each handler again).

WHAT IT IS
  * A NAMED ITEM: a short name Jason picks ("guide"; a-z, 0-9 and "-", unique per admin, shown in his list; it is
    stored in plain text, like link labels). It holds VERSIONS (1, 2, 3...; each with its date, type, size and its
    encrypted file name). Upload a new version any time, from any of his devices (the item key is wrapped to his
    Novashare devices through the keyring, exactly like an album, plus a recovery code).
  * LINKS on a named item, each with its own limits:
      version     follow the newest (null) or pinned to one version id
      mode        "download" (sview: open, then Download; EVERY delivery of the file is a counted POST /download),
                  "view" (aview: the protected viewer, watermark, hold to play, nothing to save), or
                  "stream" ("in my container": abyss-rb shows it, the file never leaves the server; NOT end-to-end)
      max_views   opens allowed (1..10000) or null = no limit
      max_downloads  deliveries allowed (download mode only) or null
      kind        "until" (an end date; the page defaults to 7 days) or "open" (no end: Jason asked for it)
      zip         download mode: the recipient's browser packs the decrypted file in a .zip (stored, no
                  compression) before saving. Chosen over "upload a zipped version": no format change on the
                  server, every version can be zipped per link, about 40 lines of JS, no library.
      pin         optional, the split-key PIN of album.py (K2 released after a right PIN; 5 wrong in a row lock it)
      guest       a Guest link: clearly labelled "Guest" (list, viewer, alert lines), MUST end (31 days at most),
                  uses capped (GUEST_MAX_USES), and a stricter per-address limit (core.GUEST_IP_LIMIT per 10 min)
      loan        a loan: ends within 31 days (quick picks 1 day / 1 week / 2 weeks / 1 month on /shares, 2 weeks
                  the default); the viewer says "returns on <date>"; at the end access stops, and a version that
                  was lent pinned and that no live link uses any more is RETURNED: its ciphertext is swept (the
                  row stays in the history as "returned"). The newest version is never swept.
  * Each link shows when it was last used, its view and download counts, and which version it last delivered.

REUSE, NOT A SECOND SYSTEM: a named item is an album record (album.py) with "managed": true; versions are album
items; links are album grants with the fields above; recipients use album.py's routes (/a/<token>, /api/a/<token>/
open|item|burn|passed|stream), its PIN, sessions, revoke, alerts and sweep. Album, share and managed routes 404
each other's records (album._kind_ok). This module adds Jason's /api/managed/* routes, the recipient's counted
POST /api/a/<token>/download, the link-field rules (grant_fields), the open alerts and the loan sweep.

SIX ANSWERS (backend-design:design, 2026-11-24)
  1 Context: HTTP routes in the Abyss FastAPI app (one uvicorn process). Callers: Jason's /shares page (admin) and
    the recipients' /a/<token> page (public, the URL is the credential). Browsers that retry on their own.
  2 Data: albums/<mid>/album.json (mode 600, atomic replace) + i-<vid> ciphertext per version + album-grants index.
    Record = album fields + {managed: true, name}. Version = item + {n, name_ct, swept_at?}. Grant = album grant +
    {mode, version, max_views, max_downloads, downloads, zip, guest, loan, last_version, last_used}.
    Invariants: never a plaintext byte, an item or version key, a link key or a PIN on the server; views never pass
    max_views and downloads never pass max_downloads (checked and counted in ONE locked step); a revoked, locked or
    ended link never opens again; a Download link's file leaves only through the counted /download.
  3 Failures: 400 bad body (plain words), 403 not admin / bad key / PIN / view-only, 404 no such item (another
    admin's too), 409 name or id taken / no version yet, 410 gone (unknown, revoked, ended, used up: one answer;
    "limit" state on /download), 413 too big, 429 limits (guest stricter).
  4 Authorization: /shares and /api/managed* admin-only in app.gate AND per handler (album._mine(.., "managed"):
    admin + by == me + managed). Recipients: token -> index -> grant, open proof on every call, session per view,
    /download needs proof + the view's session.
  5 Concurrency: every read-modify-write of album.json under album._alock (one process) with an atomic replace;
    the view claim and the download count are check-and-increment inside that lock, so two opens or downloads at
    once can never pass a limit (test_managed.py runs them in parallel). Client ids (mid, vid, gid) must be new.
  6 Observability: one print line per change (6-character ids, never a token, key, PIN or email); alert lines
    "named item <name> link for <label> was opened / downloaded / reached its limit / was revoked"; /healthz.

CRYPTO (browser: shares.js makes it, sview.js / aview.js open it; checked by test_managed.py)
  K_item    the album key of album.py (device wraps + recovery wrap, the same formats and AAD).
  version   K_v random; blob = iv12 | AES-GCM(K_v, u16 mime len | mime | ORIGINAL bytes, aad
            "abyss-album/item/v1|<mid>|<vid>"); wrap = AES-GCM(K_item, K_v, aad "abyss-album/item-key/v1|<mid>|<vid>");
            name_ct = iv12 | AES-GCM(K_item, file name, aad "abyss-managed/vname/v1|<mid>|<vid>").
  link      album.py grants: gwrap = AES-GCM(HKDF(K1 [|| K2], "abyss-album/grant-kek/v1"), K_item, aad
            "abyss-album/grant/v1|<mid>|<gid>"), proof, PIN verifier. A pinned link is pinned by the server (it is
            handed only that version's ciphertext).
"""
from __future__ import annotations

import os
import re
import time

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

import album
import app as core

router = APIRouter()
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
MODES = ("download", "view", "stream")
MAX_LIMIT = 10000
GUEST_MAX_USES = 50
SHORT_MAX = 31 * 86400                                    # guests and loans: a month at most
MAX_MANAGED = int(os.environ.get("ABYSS_MANAGED_MAX", "200"))


def _say(msg: str) -> None:
    print("abyss managed " + msg, flush=True)


def _live_versions(a: dict) -> list:
    return [i for i in a["items"] if not i.get("swept_at")]


def _limit(j: dict, key: str):
    """None (no limit) or an int 1..MAX_LIMIT; False when malformed."""
    v = j.get(key)
    if v is None:
        return None
    if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= MAX_LIMIT:
        return False
    return v


def grant_fields(a: dict, j: dict, kind: str):
    """album.make_grant calls this (under _alock) for a managed link: the extra fields, or a 400/409 answer."""
    now = int(time.time())
    if not _live_versions(a):
        return album._err(409, "Upload a version first.")
    if kind not in ("until", "open"):
        return album._err(400, "kind: until (an end date) or open (no end)")
    mode, version = j.get("mode"), j.get("version")
    if mode not in MODES:
        return album._err(400, "mode: download, view or stream")
    if version is not None:
        v = next((i for i in _live_versions(a) if i["id"] == version), None)
        if not v:
            return album._err(400, "version: one of this item's versions, or null to follow the newest")
        if mode == "stream" and v["type"] not in ("image", "video"):
            return album._err(400, "Stream only shows photos and videos.")
    max_views, max_dl = _limit(j, "max_views"), _limit(j, "max_downloads")
    if max_views is False or max_dl is False:
        return album._err(400, "max_views / max_downloads: 1 to %d, or null for no limit" % MAX_LIMIT)
    if mode != "download" and max_dl is not None:
        return album._err(400, "Only a Download link has downloads.")
    flags = {}
    for k in ("zip", "guest", "loan"):
        v = j.get(k, False)
        if not isinstance(v, bool):
            return album._err(400, k + ": true or false")
        flags[k] = v
    if flags["zip"] and mode != "download":
        return album._err(400, "Zip is for Download links.")
    until = j.get("until")                    # make_grant checks its type and range again; here only "a month"
    short_ok = isinstance(until, int) and not isinstance(until, bool) and until <= now + SHORT_MAX
    if (flags["guest"] or flags["loan"]) and (kind != "until" or not short_ok):
        return album._err(400, "A guest link or a loan needs an end date within 31 days.")
    if flags["guest"] and any(x is not None and x > GUEST_MAX_USES for x in (max_views, max_dl)):
        return album._err(400, "A guest link allows %d uses at most." % GUEST_MAX_USES)
    return {"mode": mode, "version": version, "max_views": max_views, "max_downloads": max_dl, "downloads": 0,
            "last_version": None, "last_used": None, **flags}


def _vnum(a: dict, vid) -> int | None:
    v = album._item(a, vid) if vid else None
    return int(v["n"]) if v else None


def opened_alerts(a: dict, g: dict, code: str) -> None:
    """After a managed view starts (album.grant_open): the "opened" line and, when that view was the last one
    allowed, a "reached its view limit" line."""
    vs = album._view_items(a, g)
    n = (vs[0].get("n") if vs else "?")
    lim = (" of %d" % g["max_views"]) if g.get("max_views") else ""
    album._alert(a, g, "was opened (v%s, view %d%s, code %s)" % (n, g["views"], lim, code))
    if g.get("max_views") and g["views"] >= g["max_views"]:
        album._alert(a, g, "reached its view limit (%d)" % g["max_views"])


def sweep_locked(a: dict, now: float, out: dict) -> bool:
    """With album._alock (album.sweep): a version that was lent PINNED and that no live link (or running view) pins
    any more is returned: its ciphertext is deleted and it is marked swept. The newest version always stays."""
    vs = _live_versions(a)
    if len(vs) < 2:
        return False
    newest = vs[-1]["id"]
    lent = {g["version"] for g in a["grants"] if g.get("version")}
    used = {g["version"] for g in a["grants"] if g.get("version") and (album._live(g, now) or g.get("session"))}
    changed = False
    for v in vs:
        if v["id"] != newest and v["id"] in lent and v["id"] not in used:
            try:
                os.remove(album._ipath(a["id"], v["id"]))
            except OSError:
                pass
            v["swept_at"] = int(now)
            out["versions_returned"] = out.get("versions_returned", 0) + 1
            changed = True
            _say("version returned %s v%s (ciphertext deleted)" % (a["id"][:6], v.get("n")))
    return changed


# ------------------------------------------------------------------ Jason's page and routes
@router.get("/shares")
async def shares_page(request: Request):
    if not album._me(request):
        return album._err(403, "Only Jason can manage shares.")
    page = album._static_page("shares.html")
    safe = core.HANDOFF_ORIGIN if re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?$", core.HANDOFF_ORIGIN) else ""
    return HTMLResponse(page.body.decode().replace("@@KEYRING_ORIGIN@@", safe))


def _row(a: dict, now: float) -> dict:
    """What /shares shows: never a token hash, proof, gwrap, K2 or PIN verifier (album._grant_row)."""
    return {"id": a["id"], "name": a["name"], "wraps": a["wraps"], "rwrap": a["rwrap"], "created_at": a["created_at"],
            "updated_at": a.get("updated_at"), "settings": a["settings"],
            "versions": [{"id": i["id"], "n": i.get("n"), "type": i["type"], "size": i["size"], "wrap": i["wrap"],
                          "name_ct": i.get("name_ct"), "added_at": i.get("added_at"), "swept_at": i.get("swept_at")}
                         for i in a["items"]],
            "links": [dict(album._grant_row(g, now), version_n=_vnum(a, g.get("version")))
                      for g in reversed(a["grants"])]}


@router.get("/api/managed/list")
async def list_managed(request: Request):
    me = album._me(request)
    if not me:
        return album._err(403, "Only Jason can manage shares.")
    now, out = time.time(), []
    try:
        names = os.listdir(album.ALBUMS)
    except OSError:
        names = []
    for mid in names:
        a = album.read_album(mid)
        if a and a.get("managed") and a.get("by") == me:
            out.append(_row(a, now))
    out.sort(key=lambda r: r["name"])
    return {"items": out}


@router.post("/api/managed/new")
async def new_managed(request: Request):
    """{id, name, wraps, rwrap} -> 201. Versions come next (/versions), then links (/grants)."""
    me = album._me(request)
    if not me:
        return album._err(403, "Only Jason can manage shares.")
    j = await album._json(request)
    if j is None:
        return album._err(400, "bad request")
    mid, name = str(j.get("id") or ""), str(j.get("name") or "").strip().lower()
    wraps = album._wraps_ok(j.get("wraps", []))
    if not album.ID_RE.match(mid):
        return album._err(400, "id: 22 base64url characters")
    if not NAME_RE.match(name):
        return album._err(400, "name: 1-32 of a-z, 0-9 and -, starting with a letter or digit")
    if wraps is None:
        return album._err(400, "wraps: up to %d device wraps" % album.MAX_WRAPS)
    if not album._b64d(j.get("rwrap"), album.WRAP_LEN):
        return album._err(400, "rwrap: the recovery wrap (60 bytes)")
    with album._alock:
        os.makedirs(album.ALBUMS, mode=0o700, exist_ok=True)
        mine = [a for a in (album.read_album(x) for x in os.listdir(album.ALBUMS))
                if a and a.get("managed") and a.get("by") == me]
        if len(mine) >= MAX_MANAGED:
            return album._err(429, "%d named items at most." % MAX_MANAGED)
        if any(a.get("name") == name for a in mine):
            return album._err(409, "You already have an item called %s." % name)
        try:
            os.mkdir(album._adir(mid), 0o700)
        except FileExistsError:
            return album._err(409, "That id is taken. Try again.")
        album.write_album({"v": 1, "id": mid, "by": me, "managed": True, "name": name, "created_at": int(time.time()),
                           "name_ct": "", "wraps": wraps, "rwrap": j["rwrap"],
                           "settings": {"stream": False, "hold": True, "part_seconds": 10},
                           "items": [], "grants": []})
    _say("new %s (devices %d)" % (mid[:6], len(wraps)))
    return JSONResponse({"id": mid}, status_code=201)


@router.post("/api/managed/{mid}/versions")
async def add_version(mid: str, request: Request):
    """One encrypted version (album.put_item: X-Abyss-Meta {id, type, size, wrap, name_ct}, body = ciphertext)."""
    return await album.put_item(mid, request, "managed")


@router.post("/api/managed/{mid}/settings")
async def managed_settings(mid: str, request: Request):
    """How the protected viewer plays (hold, part_seconds incl. 0 = until the finger lifts) for this item's links."""
    def fn(a, j):
        s = album._settings_ok({k: v for k, v in j.items() if k in ("hold", "part_seconds")}, a["settings"])
        if s is None:
            return album._err(400, "hold true or false; " + core.PART_SECONDS_TEXT)
        a["settings"] = s
    return await album._edit(request, mid, fn, "managed")


@router.post("/api/managed/{mid}/wraps")
async def managed_rewrap(mid: str, request: Request):
    def fn(a, j):
        w = album._wraps_ok(j.get("wraps"))
        if not w:
            return album._err(400, "wraps: 1 to %d device wraps" % album.MAX_WRAPS)
        a["wraps"] = w
    return await album._edit(request, mid, fn, "managed")


@router.post("/api/managed/{mid}/grants")
async def managed_grant(mid: str, request: Request):
    """A new link {id, label, kind: until|open, until?, gwrap, proof, pin?, mode, version, max_views,
    max_downloads, zip, guest, loan} -> the token once."""
    return await album.make_grant(mid, request, "managed")


@router.post("/api/managed/{mid}/grants/{gid}/revoke")
async def managed_revoke(mid: str, gid: str, request: Request):
    return await album.revoke_grant(mid, gid, request, "managed")


@router.delete("/api/managed/{mid}")
async def managed_delete(mid: str, request: Request):
    """The named item now: every link, every version's ciphertext, the record."""
    return await album.delete_record(mid, request, "managed")


# ------------------------------------------------------------------ the recipient's counted Download
@router.post("/api/a/{ref}/download")
async def download(ref: str, request: Request):
    """A Download link's file: proof + the view's session; downloads counted and checked in ONE locked step (two at
    once can never pass max_downloads). Answers the version's ciphertext (the browser decrypts it) and its id."""
    a, g = album._by_token(ref)
    if not g or not a.get("managed") or g.get("revoked_at") or g.get("burned_at"):
        return album._gone()
    if not album._proof_ok(g, request):
        return album._err(403, "The key doesn't match.", state="bad-key")
    slow = album._guest_slow(g, request)
    if slow:
        return slow
    if g.get("mode") != "download":
        return album._err(403, "This link is view only.", state="view-only")
    now = int(time.time())
    reached = False
    with album._alock:
        a = album.read_album(a["id"])
        g = album._grant(a, g["id"]) if a else None
        if not g or g.get("revoked_at") or g.get("burned_at") or (g["kind"] == "until" and now >= g.get("until", 0)):
            return album._gone()
        sess = album._session_of(a, g, request)
        if not sess:
            return album._err(410, "Open the link again first.", state="no-view")
        v = album._item(a, (sess["items"] or [""])[0])
        if not v or v.get("swept_at"):
            return album._gone()
        if g.get("max_downloads") and int(g.get("downloads", 0)) >= g["max_downloads"]:
            return album._err(410, "No downloads left on this link.", state="limit")
        resp = album._send_blob(album._ipath(a["id"], v["id"]))     # opens the file now (a sweep can't pull it)
        if not hasattr(resp, "body_iterator"):
            return album._gone()
        g["downloads"] = int(g.get("downloads", 0)) + 1
        g["last_used"], g["last_version"] = now, int(v.get("n", 0))
        reached = bool(g.get("max_downloads")) and g["downloads"] >= g["max_downloads"]
        album.write_album(a)
    _say("download %s/%s %d" % (a["id"][:6], g["id"][:6], g["downloads"]))
    lim = (" of %d" % g["max_downloads"]) if g.get("max_downloads") else ""
    album._alert(a, g, "was downloaded (v%s, download %d%s)" % (v.get("n"), g["downloads"], lim))
    if reached:
        album._alert(a, g, "reached its download limit (%d)" % g["max_downloads"])
    resp.headers["X-Abyss-Item"] = v["id"]
    return resp
