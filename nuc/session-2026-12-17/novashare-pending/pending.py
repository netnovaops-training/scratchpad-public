"""pending.py - Jason-only /pending page: files Novashare could not place wait here for Allow or Erase (2026-12-17).

Ticket: P2-UI-novashare-questionable-files-wait-nextcloud (Jason 12-17: "only the ones it doesn't know what to do
with"; only me; inside Novashare; Allow puts it in the right bin or folder; Erase = gone within 3 days; a suspected
file goes to quarantine and gets NO actions; hold a file, then tap more, to act on several at once).

WHAT IS LISTED
  Top-level files in UNSORTED (/srv/unsorted): the drop already puts every file it cannot place there, with a
  .intake.json note saying why (app._place_or_unsorted). Novashare's own intake.log (+ rotations) and *.lock files
  are never listed (12-17: the live log sits in this folder; erasing it from the page would break logging). Dot entries are never listed: .quarantine (virus scanner:
  infected or unchecked, rescan_held.py), .erase (this module's 3-day bin), .part files. Quarantine is shown as a
  count only, with no link and no action, on purpose.

WHO
  devices.guard (Caddy edge only, X-Auth-Level full, a household person; API: Sec-Fetch-Site same-origin +
  X-Novashare: 1) and then person == portal.ADMIN. Anyone else gets 404, so the page does not admit it exists.

ROUTES
  GET  /pending                 the page (strict CSP, script and style from /pending/static)
  GET  /pending/static/{name}   pending.js / pending.css
  GET  /pending/api/list        {items, choices, quarantined, erased}
  GET  /pending/api/file?id=[&dl=1]  the file to inspect (dl=1: always a download). Shown in the browser only for types that cannot run script
                                (images, PDF, audio, video; text types as text/plain); anything else downloads.
                                Always nosniff + a sandbox CSP.
  POST /pending/api/allow       {"ids": [...], "to": choice key, "folder": optional sub-folder}; each file only
                                where its SENDER has access (allowed_for, SSO grants); then filed through
                                app._place_or_unsorted (same duplicate check and atomic rename as an upload)
  POST /pending/api/erase       {"ids": [...]} -> moved with their notes to UNSORTED/.erase/<epoch>/; purged after
                                ERASE_DAYS (hourly thread + every list call)
IDs are the file names, accepted only if they are exactly one of the names in the listing (no path is ever built
from the request). Log lines carry counts and file names, never emails.
Outcome: written 2026-12-17; see test_pending.py for what was proven.
"""
from __future__ import annotations

import json
import mimetypes
import os
import pathlib
import re
import shutil
import threading
import time

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

import devices
import portal

router = APIRouter()
UNSORTED = pathlib.Path(os.environ.get("INTAKE_UNSORTED", "/srv/unsorted"))
ERASE = UNSORTED / ".erase"
QUARANTINE = pathlib.Path(os.environ.get("INTAKE_QUARANTINE", "/srv/unsorted/.quarantine"))
ERASE_DAYS = float(os.environ.get("PENDING_ERASE_DAYS", "3"))
HERE = pathlib.Path(__file__).resolve().parent
NOTE = ".intake.json"
SYSTEM_RE = re.compile(r"^intake\.log(\.\d+)?$|\.lock$")   # Novashare's own log (INTAKE_LOG lives here) and locks
FOLDER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,60}$")
SHOW = {  # extension -> type shown in the browser; none of these can run script on this site
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
    ".pdf": "application/pdf", ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
    ".m4v": "video/mp4", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".wav": "audio/wav",
    ".flac": "audio/flac", ".txt": "text/plain", ".csv": "text/plain", ".md": "text/plain", ".json": "text/plain",
    ".log": "text/plain", ".html": "text/plain", ".htm": "text/plain", ".svg": "text/plain", ".xml": "text/plain",
}


def _say(msg: str) -> None:
    devices._say(f"pending: {msg}")


def _admin(request: Request, api: bool) -> None:
    """Jason or nothing. Any refusal, and any other person, looks like a missing page (404)."""
    try:
        who = devices.guard(request, api=api)
    except devices.Refuse:
        raise _NotHere() from None
    if who != portal.ADMIN:
        raise _NotHere()


class _NotHere(Exception):
    """Raised for everyone who is not the admin; answered as a plain 404."""


def _note_for(f: pathlib.Path) -> pathlib.Path | None:
    """The .intake.json next to a file: '<name>.intake.json', or the older '<stem>.intake.json'."""
    for cand in (f.with_name(f.name + NOTE), f.with_name(f.stem + NOTE)):
        if cand.is_file():
            return cand
    return None


def _files() -> dict[str, pathlib.Path]:
    """Name -> path of every file waiting: top level of UNSORTED, no dot entries, no notes, no .part."""
    out = {}
    if UNSORTED.is_dir():
        for f in UNSORTED.iterdir():
            n = f.name
            if (n.startswith(".") or n.endswith(NOTE) or n.endswith(".part") or SYSTEM_RE.search(n)
                    or not f.is_file()):
                continue
            out[n] = f
    return out


def _read_note(f: pathlib.Path) -> dict:
    n = _note_for(f)
    if not n:
        return {}
    try:
        return json.loads(n.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _choices() -> dict[str, dict]:
    """Where Allow may send a file, built from the live library table (drop.toml) plus the two video libraries.
    Per-person holding places (recipe, workout: '{pending}/{person}/...') are left out: they need an import."""
    import classify
    import dropconfig
    names = getattr(portal, "NAMES", {}) or {}
    out = {}
    for kind, lib in dropconfig.LIBRARIES.items():
        if "dest" in lib and "{" not in lib["dest"]:
            label = "Paperless (documents)" if kind == "document" else f"{kind.title()} library"
            out[kind] = {"label": label, "dest": lib["dest"], "grant": lib.get("grant")}
        elif "shelf" in lib:
            for person, shelves in sorted(classify.SHELF.items()):
                if lib["shelf"] in shelves:
                    out[f"{kind}:{person}"] = {"label": f"{kind.title()}s: {names.get(person, person)}",
                                               "dest": shelves[lib["shelf"]], "grant": lib.get("grant"),
                                               "owner": person}
    import sys
    vg = getattr(sys.modules.get("app"), "VIDEO_GRANT", "") or None
    out["video"] = {"label": "Videos (general)", "dest": "/srv/media/general", "video": True, "grant": vg}
    out["video-private"] = {"label": "Videos (private)", "dest": "/srv/media/private", "video": True, "grant": vg,
                            "private": True}
    return out


def allowed_for(meta: dict, choices: dict, cache: dict) -> list[str]:
    """Choice keys this file may go to, by the SENDER's sign-in grants (Jason 12-17: "move them based on SSO
    authorization"; mom's PDF goes where mom has access). The sender's own files and unmapped senders: every
    place (the admin decides). Someone else's file: a shelf only if it is THEIR shelf, private videos only if
    their account is on PRIVATE_OK, and every grant must read "full" from the auth service (app.level_for,
    which fails closed: no answer = not allowed)."""
    import sys
    person, email = meta.get("person"), (meta.get("uploader") or "").strip().lower()
    if not person or person == portal.ADMIN or "@" not in email:
        return list(choices)
    app = sys.modules["app"]
    ok = []
    for key, c in choices.items():
        if c.get("owner") and c["owner"] != person:
            continue
        if c.get("private") and email not in portal.PRIVATE_OK:
            continue
        g = c.get("grant")
        if g:
            if g not in cache:
                cache[g] = app.level_for(email, g)
            if cache[g] != "full":
                continue
        ok.append(key)
    return ok


def purge(now: float | None = None) -> int:
    """Delete erase-bin batches older than ERASE_DAYS. Returns how many batches went."""
    now = now or time.time()
    gone = 0
    if ERASE.is_dir():
        for d in ERASE.iterdir():
            try:
                stamp = float(d.name.split("-")[0])
            except ValueError:
                continue
            if now - stamp > ERASE_DAYS * 86400:
                shutil.rmtree(d, ignore_errors=True)
                gone += 1
    if gone:
        _say(f"purged {gone} erase batch(es) older than {ERASE_DAYS:g} days")
    return gone


def _purge_loop() -> None:
    while True:
        time.sleep(3600)
        try:
            purge()
        except Exception as e:  # noqa: BLE001 -- keep the thread alive; say what happened
            _say(f"purge failed: {type(e).__name__}")


if os.environ.get("PENDING_SWEEP", "1") == "1":
    threading.Thread(target=_purge_loop, name="pending-purge", daemon=True).start()


def _no(code: int, words: str) -> JSONResponse:
    return JSONResponse({"error": words}, status_code=code)


def _ids(body: dict, files: dict) -> list[str] | None:
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 500 or not all(isinstance(i, str) for i in ids):
        return None
    return [i for i in dict.fromkeys(ids) if i in files]


@router.get("/pending", response_class=HTMLResponse)
def page(request: Request):
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    css, js = (HERE / "pending_static" / "pending.css"), (HERE / "pending_static" / "pending.js")
    ver = int(max(css.stat().st_mtime, js.stat().st_mtime))
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Pending files - Novashare</title>
<link rel="stylesheet" href="/pending/static/pending.css?v={ver}">
<header><a href="/" class="back">Novashare</a><h1>Pending files</h1></header>
<main>
<p class="lead">Files Novashare did not know what to do with. Open one to look at it. Hold a file to select it,
then tap more. <strong>Allow</strong> files them; <strong>Erase</strong> deletes them for good after
{ERASE_DAYS:g} days.</p>
<p id="status" role="status" aria-live="polite"></p>
<ul id="list" class="list"></ul>
<p id="quar" class="quar"></p>
</main>
<div id="bar" class="bar" hidden>
  <span id="count"></span>
  <label>To <select id="to"></select></label>
  <label>Folder <input id="folder" placeholder="optional" maxlength="61" autocomplete="off"></label>
  <button id="allow" type="button">Allow</button>
  <button id="erase" type="button" class="danger">Erase</button>
  <button id="clear" type="button" class="ghost">Cancel</button>
</div>
<script src="/pending/static/pending.js?v={ver}"></script>
</html>"""
    return HTMLResponse(html, headers={
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                                   "media-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
                                   "frame-ancestors 'none'",
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"})


@router.get("/pending/static/{name}")
def static(name: str, request: Request):
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    if name not in ("pending.js", "pending.css"):
        return Response("Not Found", status_code=404)
    kind = "text/javascript" if name.endswith(".js") else "text/css"
    return FileResponse(HERE / "pending_static" / name, media_type=kind,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"})


@router.get("/pending/api/list")
def list_items(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    purge()
    items, choices = [], _choices()
    for name, f in sorted(_files().items(), key=lambda kv: kv[1].stat().st_mtime, reverse=True):
        note = _read_note(f)
        ext = f.suffix.lower()
        cache: dict = {}
        items.append({
            "allowed": allowed_for(note, choices, cache),
            "id": name, "name": name, "size": f.stat().st_size,
            "at": note.get("at") or time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)),
            "from": note.get("person") or "unknown", "why": note.get("why") or "no note",
            "kind": note.get("kind") or "unknown",
            "show": SHOW.get(ext, ""), "image": SHOW.get(ext, "").startswith("image/"),
        })
    quar = sum(1 for d in QUARANTINE.iterdir() if d.is_dir()) if QUARANTINE.is_dir() else 0
    erased = sum(1 for d in ERASE.iterdir()) if ERASE.is_dir() else 0
    ch = [{"key": k, "label": v["label"]} for k, v in choices.items()]
    return JSONResponse({"items": items, "choices": ch, "quarantined": quar, "erased_batches": erased},
                        headers={"Cache-Control": "no-store"})


@router.get("/pending/api/file")
def file(request: Request, id: str = "", dl: int = 0):  # noqa: A002 -- the query name the page uses
    try:
        _admin(request, api=False)   # opened by <img>/<a>: no custom header possible; same identity check
    except _NotHere:
        return Response("Not Found", status_code=404)
    f = _files().get(id)
    if not f:
        return Response("Not Found", status_code=404)
    shown = SHOW.get(f.suffix.lower())
    safe = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
            "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; media-src 'self'; "
                                       "style-src 'unsafe-inline'; object-src 'self'"}
    if shown == "application/pdf":
        safe["Content-Security-Policy"] = "default-src 'none'; object-src 'self'"   # the PDF viewer refuses sandbox
    if shown and not dl:
        return FileResponse(f, media_type=shown + ("; charset=utf-8" if shown == "text/plain" else ""),
                            headers=safe, content_disposition_type="inline", filename=f.name)
    return FileResponse(f, media_type="application/octet-stream", headers=safe,
                        content_disposition_type="attachment", filename=f.name)


async def _body(request: Request) -> dict:
    try:
        b = await request.json()
    except ValueError:
        return {}
    return b if isinstance(b, dict) else {}


@router.post("/pending/api/allow")
async def allow(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    body = await _body(request)
    files = _files()
    ids = _ids(body, files)
    choices = _choices()
    choice = choices.get(body.get("to") or "")
    folder = (body.get("folder") or "").strip()
    if ids is None or not choice:
        return _no(400, "Pick files and where they go.")
    if folder and (not FOLDER_RE.match(folder) or ".." in folder):
        return _no(400, "Folder name: letters, numbers, spaces, dot, dash or underscore (up to 61).")
    import sys
    from starlette.concurrency import run_in_threadpool
    app = sys.modules["app"]
    dest = pathlib.Path(choice["dest"]) / folder if folder else pathlib.Path(choice["dest"])
    done, skipped = [], []
    for name in ids:
        f = files[name]
        if choice.get("video") and f.suffix.lower() not in app.VIDEO_EXT:
            skipped.append({"id": name, "why": "not a video file"})
            continue
        note = _note_for(f)
        meta = _read_note(f)
        if body["to"] not in await run_in_threadpool(allowed_for, meta, choices, {}):
            skipped.append({"id": name, "why": "the sender has no access there"})
            continue
        verdict = {"kind": body["to"].split(":")[0], "person": meta.get("person"), "dest": str(dest),
                   "unpack": False, "why": "allowed by the admin on /pending"}
        try:
            digest = await run_in_threadpool(app.sha256, f)
            res = await run_in_threadpool(app._place_or_unsorted, f, name, digest, verdict, {})
        except Exception as e:  # noqa: BLE001 -- report per file, keep going
            skipped.append({"id": name, "why": f"could not file it ({type(e).__name__})"})
            continue
        if note:
            note.unlink(missing_ok=True)
        done.append({"id": name, "status": res.get("status")})
    _say(f"allowed {len(done)} file(s) to {choice['label']}{' / ' + folder if folder else ''}; "
         f"skipped {len(skipped)}")
    return JSONResponse({"done": done, "skipped": skipped})


@router.post("/pending/api/erase")
async def erase(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    body = await _body(request)
    files = _files()
    ids = _ids(body, files)
    if not ids:
        return _no(400, "Pick files to erase.")
    batch = ERASE / f"{time.time():.3f}-{os.urandom(3).hex()}"
    batch.mkdir(parents=True, exist_ok=False)
    for name in ids:
        f = files[name]
        note = _note_for(f)
        shutil.move(str(f), str(batch / name))
        if note:
            shutil.move(str(note), str(batch / note.name))
    _say(f"erased {len(ids)} file(s) into the {ERASE_DAYS:g}-day bin")
    return JSONResponse({"done": [{"id": i} for i in ids], "purge_after_days": ERASE_DAYS})
