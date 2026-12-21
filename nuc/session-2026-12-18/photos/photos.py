"""photos.py - Jason-only /photos page: the photos people send through Novashare, tagged by sender (2026-12-18).

Ticket: P2-UI-novashare-private-photo-library-sender-tag (Jason 12-18: "a way to know who sent it with a tag, a way to
delete them, and move them to a project"; stored on the vault NVMe; the folder must NOT be visible to anyone else;
"convert raw photos to WEBP").

WHERE
  PHOTOS (/srv/photos = NUC /mnt/vault/photos-inbox, served by nothing else): one folder per sender, <person>/...
  The first folder of a photo's path IS its sender tag. classify.py files a photo (an image with no readable text,
  or a zip that is mostly camera pictures) into PHOTOS/<person>/ with the usual .intake.json note.
  PROJECTS (/srv/projects = /mnt/vault/projects): Move puts photos in <project>/<sender>/.
  .trash/<epoch>/...: Delete moves files (with their notes) here; purged after TRASH_DAYS (30).
  .thumbs/: cached small WebP previews.

TIDY (on every list call, under a lock)
  - a zip in PHOTOS is unpacked next to itself into <zip name>/ (pictures only, flat names, size and count caps,
    no path from inside the zip is ever used), then the zip goes to the trash;
  - a RAW camera file (NEF, DNG, CR2, ARW, ...) becomes <name>.webp from its full-size embedded preview (no new
    dependency); the RAW goes to the trash. A RAW whose preview is too small (< 1200 px) is left as it is.

WHO
  devices.guard (Caddy edge only, X-Auth-Level full, a household person; API: Sec-Fetch-Site same-origin +
  X-Novashare: 1) and then person == portal.ADMIN. Anyone else gets 404, so the page does not admit it exists.

ROUTES
  GET  /photos                      page (strict CSP; script and style from /photos/static)
  GET  /photos/static/{name}        photos.js / photos.css
  GET  /photos/api/list             {items:[{id,name,from,at,size,show}], senders, projects, trashed}
  GET  /photos/api/thumb?id=        small WebP preview (cached)
  GET  /photos/api/file?id=[&dl=1]  the photo (images inline; anything else downloads), nosniff + sandbox CSP
  POST /photos/api/delete {ids}           -> .trash (30 days)
  POST /photos/api/move   {ids, project}  -> PROJECTS/<project>/<sender>/ (project made if new)
IDs are relative paths accepted only if they are exactly one of the paths in the listing (never joined from input).
Outcome: written 2026-12-18; see test_photos.py for what was proven.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import threading
import time
import zipfile

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

import devices
import portal

router = APIRouter()
PHOTOS = pathlib.Path(os.environ.get("INTAKE_PHOTOS", "/srv/photos"))
PROJECTS = pathlib.Path(os.environ.get("INTAKE_PROJECTS", "/srv/projects"))
TRASH, THUMBS = PHOTOS / ".trash", PHOTOS / ".thumbs"
TRASH_DAYS = float(os.environ.get("PHOTOS_TRASH_DAYS", "30"))
HERE = pathlib.Path(__file__).resolve().parent
NOTE = ".intake.json"
SHOW = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif",
        ".avif": "image/avif"}
IMG = set(SHOW) | {".heic", ".heif", ".tif", ".tiff", ".bmp"}
RAW = {".nef", ".nrw", ".dng", ".cr2", ".cr3", ".arw", ".orf", ".rw2", ".raf", ".pef", ".srw"}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,60}$")
ZIP_MAX_FILES, ZIP_MAX_BYTES = 20000, 40 * 2**30
RAW_MIN_SIDE = 1200
_LOCK = threading.Lock()


def _say(msg: str) -> None:
    devices._say(f"photos: {msg}")


class _NotHere(Exception):
    """Raised for everyone who is not the admin; answered as a plain 404."""


def _admin(request: Request, api: bool) -> None:
    try:
        who = devices.guard(request, api=api)
    except devices.Refuse:
        raise _NotHere() from None
    if who != portal.ADMIN:
        raise _NotHere()


def _hidden(rel: pathlib.PurePosixPath) -> bool:
    return any(p.startswith(".") for p in rel.parts)


def _files() -> dict[str, pathlib.Path]:
    """Relative path -> file, for every picture under PHOTOS (no dot folders, no notes, no .part)."""
    out = {}
    if PHOTOS.is_dir():
        for f in PHOTOS.rglob("*"):
            rel = pathlib.PurePosixPath(f.relative_to(PHOTOS).as_posix())
            if (len(rel.parts) < 2 or _hidden(rel) or f.suffix.lower() not in IMG | RAW or not f.is_file()
                    or f.is_symlink()):
                continue
            out[str(rel)] = f
    return out


def _note_for(f: pathlib.Path) -> pathlib.Path | None:
    for cand in (f.with_name(f.name + NOTE), f.with_name(f.stem + NOTE)):
        if cand.is_file():
            return cand
    return None


def _free(d: pathlib.Path, name: str) -> pathlib.Path:
    """A path in d named `name`, or name-2, -3 ... when taken."""
    t, n = d / name, 2
    stem, suf = pathlib.PurePosixPath(name).stem, pathlib.PurePosixPath(name).suffix
    while t.exists():
        t, n = d / f"{stem}-{n}{suf}", n + 1
    return t


def _to_trash(files: list[pathlib.Path], batch: pathlib.Path | None = None) -> pathlib.Path:
    batch = batch or TRASH / f"{time.time():.3f}-{os.urandom(3).hex()}"
    for f in files:
        rel = f.relative_to(PHOTOS)
        dest = batch / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        note = _note_for(f)
        shutil.move(str(f), str(dest))
        if note:
            shutil.move(str(note), str(dest.parent / note.name))
    return batch


def _unzip(z: pathlib.Path) -> int:
    """Pictures from one zip into <zip stem>/ beside it; flat names only; caps on count and size. Returns count."""
    out = _free(z.parent, re.sub(r"[^A-Za-z0-9 ._-]", "_", z.stem)[:60] or "zip")
    n = 0
    with zipfile.ZipFile(z) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()
                 and pathlib.PurePosixPath(i.filename).suffix.lower() in IMG | RAW]
        if len(infos) > ZIP_MAX_FILES or sum(i.file_size for i in infos) > ZIP_MAX_BYTES:
            raise ValueError("zip too big to unpack")
        out.mkdir(parents=True)
        for i in infos:
            base = re.sub(r"[^A-Za-z0-9 ._()-]", "_", pathlib.PurePosixPath(i.filename).name)[:120]
            if not base or base.startswith("."):
                continue
            dest = _free(out, base)
            with zf.open(i) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            n += 1
    return n


def _raw_preview(f: pathlib.Path) -> bytes | None:
    """The largest JPEG embedded in a RAW file (cameras store a full-size one), or None. Each JPEG start marker is
    opened with Pillow (header only) and measured; the biggest wins. Bytes from that start to the end of the file
    are returned: the decoder stops at its own end marker (12-18: cutting at the first end marker glued the small
    thumbnail to the big preview)."""
    from PIL import Image
    data = f.read_bytes()
    best, area, i, tries = None, 0, 0, 0
    while tries < 64:
        s = data.find(b"\xff\xd8\xff", i)
        if s < 0:
            break
        tries += 1
        i = s + 3
        try:
            w, h = Image.open(io.BytesIO(data[s:s + 65536 * 4])).size
        except Exception:  # noqa: BLE001 -- not a real JPEG start
            continue
        if w * h > area:
            best, area = s, w * h
    return data[best:] if best is not None else None


def _raw_to_webp(f: pathlib.Path) -> pathlib.Path | None:
    from PIL import Image, ImageOps
    jpg = _raw_preview(f)
    if not jpg:
        return None
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(jpg)))
    if max(im.size) < RAW_MIN_SIDE:
        return None
    dest = _free(f.parent, f.stem + ".webp")
    tmp = dest.with_name(f".{dest.name}.{os.urandom(3).hex()}.part")   # never listed half-written
    im.convert("RGB").save(tmp, "WEBP", quality=85, method=5)
    os.replace(tmp, dest)
    note = _note_for(f)
    if note:
        shutil.copy(str(note), str(dest.with_name(dest.name + NOTE)))
    return dest


def tidy() -> None:
    """Unpack zips, turn RAW files into WebP (see the header). Never raises; says what it did."""
    if not PHOTOS.is_dir() or not _LOCK.acquire(blocking=False):
        return
    try:
        for z in [z for z in PHOTOS.rglob("*.zip") if not _hidden(pathlib.PurePosixPath(z.relative_to(PHOTOS).as_posix()))]:
            try:
                n = _unzip(z)
                _to_trash([z])
                _say(f"unpacked {n} picture(s) from a zip")
            except Exception as e:  # noqa: BLE001 -- leave the zip, say why
                _say(f"zip left as is ({type(e).__name__})")
        for f in [f for f in _files().values() if f.suffix.lower() in RAW]:
            try:
                if _raw_to_webp(f):
                    _to_trash([f])
            except Exception as e:  # noqa: BLE001
                _say(f"raw left as is ({type(e).__name__})")
    finally:
        _LOCK.release()


def purge(now: float | None = None) -> int:
    now = now or time.time()
    gone = 0
    if TRASH.is_dir():
        for d in TRASH.iterdir():
            try:
                stamp = float(d.name.split("-")[0])
            except ValueError:
                continue
            if now - stamp > TRASH_DAYS * 86400:
                shutil.rmtree(d, ignore_errors=True)
                gone += 1
    return gone


def _loop() -> None:
    while True:
        time.sleep(3600)
        try:
            purge()
            tidy()
        except Exception as e:  # noqa: BLE001
            _say(f"hourly tidy failed: {type(e).__name__}")


if os.environ.get("PHOTOS_SWEEP", "1") == "1":
    threading.Thread(target=_loop, name="photos-tidy", daemon=True).start()


def _no(code: int, words: str) -> JSONResponse:
    return JSONResponse({"error": words}, status_code=code)


def _projects() -> list[str]:
    return sorted(d.name for d in PROJECTS.iterdir() if d.is_dir() and not d.name.startswith(".")) \
        if PROJECTS.is_dir() else []


async def _body(request: Request) -> dict:
    try:
        b = await request.json()
    except ValueError:
        return {}
    return b if isinstance(b, dict) else {}


def _ids(body: dict, files: dict) -> list[str] | None:
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 2000 or not all(isinstance(i, str) for i in ids):
        return None
    return [i for i in dict.fromkeys(ids) if i in files]


CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


@router.get("/photos", response_class=HTMLResponse)
def page(request: Request):
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    st = HERE / "photos_static"
    ver = int(max((st / "photos.css").stat().st_mtime, (st / "photos.js").stat().st_mtime))
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Photos - Novashare</title>
<link rel="stylesheet" href="/photos/static/photos.css?v={ver}">
<header><a href="/" class="back">Novashare</a><h1>Photos</h1></header>
<main>
<p class="lead">Photos people sent you, tagged by who sent them. Tap a photo to open it; tick photos to delete them or
move them to a project. Deleted photos can be got back for {TRASH_DAYS:g} days.</p>
<div class="filters">
  <label>Sent by <select id="who"><option value="">Everyone</option></select></label>
  <label>Month <select id="month"><option value="">Any time</option></select></label>
  <button id="all" type="button" class="ghost">Select all shown</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<ul id="grid" class="grid"></ul>
<button id="more" type="button" class="ghost" hidden>Show more</button>
</main>
<div id="bar" class="bar" hidden>
  <span id="count"></span>
  <label>Project <input id="project" list="projects" placeholder="name" maxlength="61" autocomplete="off"></label>
  <datalist id="projects"></datalist>
  <button id="move" type="button">Move</button>
  <button id="delete" type="button" class="danger">Delete</button>
  <button id="clear" type="button" class="ghost">Cancel</button>
</div>
<script src="/photos/static/photos.js?v={ver}"></script>
</html>"""
    return HTMLResponse(html, headers={"Content-Security-Policy": CSP, "Cache-Control": "no-store",
                                       "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"})


@router.get("/photos/static/{name}")
def static(name: str, request: Request):
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    if name not in ("photos.js", "photos.css"):
        return Response("Not Found", status_code=404)
    return FileResponse(HERE / "photos_static" / name, media_type="text/javascript" if name.endswith(".js") else "text/css",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"})


@router.get("/photos/api/list")
def list_items(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    purge()
    threading.Thread(target=tidy, name="photos-tidy-now", daemon=True).start()   # big zips: never block
    names = getattr(portal, "NAMES", {}) or {}
    items = []
    for rel, f in _files().items():
        st = f.stat()
        sender = rel.split("/", 1)[0]
        items.append({"id": rel, "name": f.name, "from": sender, "fromName": names.get(sender, sender),
                      "at": time.strftime("%Y-%m-%d", time.localtime(st.st_mtime)), "t": st.st_mtime,
                      "size": st.st_size, "show": f.suffix.lower() in SHOW})
    items.sort(key=lambda i: i["t"], reverse=True)
    senders = sorted({(i["from"], i["fromName"]) for i in items})
    trashed = sum(1 for _ in TRASH.iterdir()) if TRASH.is_dir() else 0
    return JSONResponse({"items": items, "senders": [{"id": s, "name": n} for s, n in senders],
                         "projects": _projects(), "trash_batches": trashed,
                         "busy": _LOCK.locked()}, headers={"Cache-Control": "no-store"})


SAFE = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'"}


@router.get("/photos/api/thumb")
def thumb(request: Request, id: str = ""):  # noqa: A002 -- the query name the page uses
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    f = _files().get(id)
    if not f:
        return Response("Not Found", status_code=404)
    st = f.stat()
    key = hashlib.sha256(f"{id}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()[:32]
    t = THUMBS / f"{key}.webp"
    if not t.is_file():
        from PIL import Image, ImageOps
        try:
            src = io.BytesIO(_raw_preview(f) or b"") if f.suffix.lower() in RAW else f
            im = Image.open(src)
            im.draft("RGB", (960, 960))   # JPEG: decode at 1/2-1/8 size (25 MB photos took seconds each)
            im = ImageOps.exif_transpose(im)
            im.thumbnail((480, 480))
            THUMBS.mkdir(parents=True, exist_ok=True)
            tmp = t.with_suffix(f".{os.urandom(3).hex()}.part")
            im.convert("RGB").save(tmp, "WEBP", quality=72)
            os.replace(tmp, t)
        except Exception:  # noqa: BLE001 -- a picture Pillow cannot read (HEIC) simply has no preview
            return Response("Not Found", status_code=404)
    return FileResponse(t, media_type="image/webp", headers={**SAFE, "Cache-Control": "private, max-age=86400"})


@router.get("/photos/api/file")
def file(request: Request, id: str = "", dl: int = 0):  # noqa: A002
    try:
        _admin(request, api=False)
    except _NotHere:
        return Response("Not Found", status_code=404)
    f = _files().get(id)
    if not f:
        return Response("Not Found", status_code=404)
    shown = SHOW.get(f.suffix.lower())
    h = {**SAFE, "Cache-Control": "no-store"}
    if shown and not dl:
        return FileResponse(f, media_type=shown, headers=h, content_disposition_type="inline", filename=f.name)
    return FileResponse(f, media_type="application/octet-stream", headers=h,
                        content_disposition_type="attachment", filename=f.name)


@router.post("/photos/api/delete")
async def delete(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    files = _files()
    ids = _ids(await _body(request), files)
    if not ids:
        return _no(400, "Pick photos to delete.")
    _to_trash([files[i] for i in ids])
    _say(f"deleted {len(ids)} photo(s) into the {TRASH_DAYS:g}-day trash")
    return JSONResponse({"done": [{"id": i} for i in ids], "purge_after_days": TRASH_DAYS})


@router.post("/photos/api/move")
async def move(request: Request):
    try:
        _admin(request, api=True)
    except _NotHere:
        return Response("Not Found", status_code=404)
    body = await _body(request)
    files = _files()
    ids = _ids(body, files)
    project = (body.get("project") or "").strip()
    if not ids:
        return _no(400, "Pick photos to move.")
    if not NAME_RE.match(project) or ".." in project:
        return _no(400, "Project name: letters, numbers, spaces, dot, dash or underscore (up to 61).")
    for i in ids:
        f = files[i]
        d = PROJECTS / project / i.split("/", 1)[0]
        d.mkdir(parents=True, exist_ok=True)
        note = _note_for(f)
        dest = _free(d, f.name)
        shutil.move(str(f), str(dest))
        if note:
            shutil.move(str(note), str(dest.with_name(dest.name + NOTE)))
    _say(f"moved {len(ids)} photo(s) to a project")
    return JSONResponse({"done": [{"id": i} for i in ids], "project": project})
