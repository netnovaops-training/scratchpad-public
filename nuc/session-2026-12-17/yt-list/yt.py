"""yt.py - the /yt song list: YouTube Music songs Jason does not own yet (2026-12-17).

Jason, 2026-12-17: "Don't download yt song" / "Give me a list of songs instead under /yt" / "That are unique and
I'll add them and update the list as I find them". So nothing is downloaded: this page lists the songs, he gets
them himself and ticks "Found" as he goes.

DATA (folder YT_DIR, default /srv/yt = NUC ~/yt-list)
  catalog.json   built once on the PC by build_list.py: the Takeout "music library songs.csv" (1,361 rows) minus
                 repeats and minus songs already in Navidrome (artist + title match). [{id, title, album, artists}]
  wanted.jsonl   song links shared to Novashare (link_route.add_song) or typed on this page. {url, title, by, at}
  found.json     {song key: unix time}  - what Jason has ticked. Key = YouTube video id, else the link/text.

ROUTES (signed-in, X-Auth-Level full, Jason only; guards reused from devices.guard)
  GET  /yt                 the page (strict CSP, no inline script)
  GET  /yt/static/<file>   yt.js, yt.css
  GET  /yt/api/list        {songs: [...], found: {...}}
  POST /yt/api/found       {key, found: bool}  idempotent
  POST /yt/api/add         {text}  a link or "artist - title"; the same text twice = kept once
"""
from __future__ import annotations

import hashlib, html, json, os, pathlib, re, threading, time, urllib.parse

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

import devices

router = APIRouter()
YT_DIR = pathlib.Path(os.environ.get("YT_DIR", "/srv/yt"))
OWNER = os.environ.get("YT_OWNER", "jason")
_LOCK = threading.Lock()
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _vid(url: str) -> str | None:
    """YouTube video id from a watch / youtu.be / shorts link, else None."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    if host.endswith("youtu.be"):
        v = u.path.strip("/").split("/")[0]
    elif "youtube.com" in host:
        v = urllib.parse.parse_qs(u.query).get("v", [""])[0] or (u.path.split("/shorts/")[-1] if "/shorts/" in u.path else "")
    else:
        return None
    return v if _ID.match(v or "") else None


def _read_json(name: str, empty):
    p = YT_DIR / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty


def _write_json(name: str, data) -> None:
    YT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = YT_DIR / (name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(YT_DIR / name)


def songs() -> list[dict]:
    """Catalog songs, then shared/typed ones (newest first), each with a stable key and a YouTube Music link."""
    out = [{"key": s["id"], "title": s["title"], "album": s.get("album", ""), "artists": s.get("artists", []),
            "link": f"https://music.youtube.com/watch?v={s['id']}", "from": "library"}
           for s in _read_json("catalog.json", []) if _ID.match(s.get("id", ""))]
    have = {s["key"] for s in out}
    extra = []
    p = YT_DIR / "wanted.jsonl"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                w = json.loads(line)
            except ValueError:
                continue
            url = w.get("url", "")
            key = _vid(url) or url
            if not key or key in have:
                continue
            have.add(key)
            link = f"https://music.youtube.com/watch?v={key}" if _ID.match(key) else (
                url if url.startswith("https://") else f"https://music.youtube.com/search?q={urllib.parse.quote(url)}")
            extra.append({"key": key, "title": w.get("title") or url, "album": "", "artists": [], "link": link,
                          "from": "added", "at": w.get("at", 0)})
    extra.sort(key=lambda s: -s["at"])
    return extra + out


def add(text: str, person: str) -> dict:
    """Save one link or 'artist - title' line, same as a Novashare share (link_route.add_song writes this file)."""
    text = " ".join((text or "").split())[:300]
    if not text:
        raise devices.Refuse(400, "empty", "Type a song or paste a link.")
    with _LOCK:
        p = YT_DIR / "wanted.jsonl"
        if p.exists() and any(json.loads(l).get("url") == text for l in p.read_text(encoding="utf-8").splitlines() if l.strip()):
            return {"ok": True, "kept": True}
        YT_DIR.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"url": text, "title": "" if text.startswith("http") else text, "by": person,
                                "at": int(time.time())}, ensure_ascii=False) + "\n")
    return {"ok": True}


def mark(key: str, found: bool) -> dict:
    key = (key or "")[:300]
    if not key:
        raise devices.Refuse(400, "empty", "No song given.")
    with _LOCK:
        f = _read_json("found.json", {})
        if found:
            f.setdefault(key, int(time.time()))
        else:
            f.pop(key, None)
        _write_json("found.json", f)
    return {"ok": True, "found": found}


def _guard(request: Request, api: bool = True) -> str:
    person = devices.guard(request, api=api)
    if person != OWNER:
        raise devices.Refuse(403, "not_owner", "This list is Jason's.")
    return person


def _err(e: devices.Refuse) -> JSONResponse:
    return JSONResponse({"error": e.words, "code": e.code}, status_code=e.status, headers={"Cache-Control": "no-store"})


HERE = pathlib.Path(__file__).parent
JS = (HERE / "yt_static" / "yt.js").read_bytes()
CSS = (HERE / "yt_static" / "yt.css").read_bytes()


def _sri(b: bytes) -> str:
    import base64
    return "sha384-" + base64.b64encode(hashlib.sha384(b).digest()).decode()


PAGE = f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Songs to find</title>
<link rel=stylesheet href="/yt/static/yt.css" integrity="{_sri(CSS)}">
<script type=module src="/yt/static/yt.js" integrity="{_sri(JS)}"></script>
</head><body><main>
<header><h1>Songs to find</h1>
<p id=count class=dim role=status>Loading...</p></header>
<form id=add><label for=addtext>Add a song</label>
<div class=row><input id=addtext name=text autocomplete=off placeholder="Artist - title, or a YouTube link">
<button type=submit>Add</button></div></form>
<div class=tools><label for=q class=sr>Search</label><input id=q type=search placeholder="Search songs or artists">
<label class=check><input id=hide type=checkbox checked> Hide found</label></div>
<ol id=list></ol>
</main></body></html>"""


@router.get("/yt", response_class=HTMLResponse)
async def yt_page(request: Request):
    try:
        _guard(request, api=False)
    except devices.Refuse as e:
        return HTMLResponse(f"<!doctype html><title>Songs</title><p>{html.escape(e.words)}</p>", status_code=e.status,
                            headers=devices.PAGE_HEADERS)
    return HTMLResponse(PAGE, headers=devices.PAGE_HEADERS)


@router.get("/yt/static/{name}")
async def yt_static(name: str):
    if name == "yt.js":
        return Response(JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})
    if name == "yt.css":
        return Response(CSS, media_type="text/css", headers={"Cache-Control": "no-cache"})
    return Response(status_code=404)


@router.get("/yt/api/list")
async def yt_list(request: Request):
    try:
        _guard(request)
    except devices.Refuse as e:
        return _err(e)
    return JSONResponse({"songs": songs(), "found": _read_json("found.json", {})}, headers={"Cache-Control": "no-store"})


@router.post("/yt/api/found")
async def yt_found(request: Request):
    try:
        _guard(request)
        body = await request.json()
        return JSONResponse(mark(str(body.get("key", "")), bool(body.get("found"))))
    except devices.Refuse as e:
        return _err(e)
    except ValueError:
        return _err(devices.Refuse(400, "bad_request", "That request was not understood."))


@router.post("/yt/api/add")
async def yt_add(request: Request):
    try:
        person = _guard(request)
        body = await request.json()
        return JSONResponse(add(str(body.get("text", "")), person))
    except devices.Refuse as e:
        return _err(e)
    except ValueError:
        return _err(devices.Refuse(400, "bad_request", "That request was not understood."))
