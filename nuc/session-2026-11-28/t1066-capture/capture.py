"""capture.py - send a page, file or link to Novashare from any device in one step, with a per-device key (T1066).

Jason, 2026-11-28: capture "by sharing the page link", or select a PDF / picture / movie / link in the browser,
"or if you have to login ... download first in the browser, then send it to Novashare"; simple, no new app.
Decided with him the same night (option 2): no app of our own. Each platform uses a ready-made helper:
  - desktop browsers: the SingleFile extension (free, AGPL) saves the page AS THE BROWSER SEES IT (so pages behind
    a login work) and its "upload to a REST Form API" destination POSTs it here: multipart, field "file" + "url",
    header "Authorization: Bearer <key>", expects 200/201/202 + JSON (checked in SingleFile's source,
    src/lib/rest-form-api/index.js, 2026-11-28);
  - Windows files: a "Send to > Novashare" entry (capture_sendto.ps1, served at /capture/sendto.ps1);
  - iPhone: an Apple Shortcut in the Share menu (iOS still has no Web Share Target for web apps, WebKit bug 194593);
  - Android: the web app's own Share menu entry (/share) already does this; unchanged here.

DOORS
  POST /capture                  the helpers' door. Caddy skips sign-in for exactly this path + POST/OPTIONS; the
                                 key in "Authorization: Bearer" is the ONLY identity (X-Auth-* is stripped by Caddy
                                 and ignored here). Fields: file (0..n), url, title, text. Same pipeline as a phone
                                 share: share.process() (virus check, classify, place, failures kept in .failed).
                                 A saved web page (.html/.htm, what SingleFile sends) is printed to PDF first by
                                 Paperless's own Gotenberg (file:// only, JavaScript off), so it lands in Paperless.
  OPTIONS /capture               CORS preflight, answered only for browser-extension origins.
  GET  /capture/                 signed-in page: make a key for a device, see / revoke keys, setup steps.
  POST /capture/api/keys         same-origin, full access: new key (shown once). Body {"label": "..."}.
  GET  /capture/api/keys         same-origin: this person's keys (label, made, last used, revoked; never the key).
  POST /capture/api/keys/<id>/revoke   same-origin: turn one key off.

WHY A KEY AND NOT THE SIGN-IN COOKIE: helpers (an extension's background fetch, PowerShell, Shortcuts) cannot do
the sign-in page. The key is per device, stored here only as SHA-256, tied to one person, revocable; it is never
in a URL (so never in a log or Referer). Cross-site forgery is not possible: a web page cannot set an
Authorization header on another origin without a CORS preflight, and preflight is allowed only for extension origins.

GUARDS: at most MAX_KEYS live keys per person (oldest revoked), PER_HOUR captures per person, the same content
(SHA-256 of the bytes, or of the link) from one person within DEDUPE_S is answered "already saved", body size
capped by the gatekeeper (MAX_MB) and Caddy. Logs: person id, kind, size, outcome; never the key, never the link.
"""
from __future__ import annotations

import hashlib
import html
import os
import pathlib
import re
import secrets
import sqlite3
import tempfile
import threading
import time

import httpx
from fastapi import APIRouter, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

import site_assets

router = APIRouter()

MAX_KEYS = int(os.environ.get("INTAKE_CAPTURE_KEYS_MAX", "10"))
PER_HOUR = int(os.environ.get("INTAKE_CAPTURE_PER_HOUR", "120"))
DEDUPE_S = 600
KEY_RE = re.compile(r"ns_[A-Za-z0-9_-]{43}")          # "ns_" + secrets.token_urlsafe(32)
EXT_ORIGIN = re.compile(r"(chrome|moz|safari-web)-extension://[A-Za-z0-9._-]+")
HTML_EXT = (".html", ".htm")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS capture_keys (
  key_hash  TEXT PRIMARY KEY,
  person    TEXT NOT NULL,
  email     TEXT NOT NULL,
  label     TEXT NOT NULL,
  created   REAL NOT NULL,
  last_used REAL,
  revoked   REAL
);
CREATE INDEX IF NOT EXISTS capture_keys_person ON capture_keys(person, revoked);
CREATE TABLE IF NOT EXISTS captured (
  person TEXT NOT NULL,
  digest TEXT NOT NULL,
  at     REAL NOT NULL,
  ok     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS captured_person_at ON captured(person, at);
"""
_INIT = threading.Lock()
_READY: set[str] = set()


def db_path() -> pathlib.Path:
    """INTAKE_CAPTURE_DB, else capture.db beside the resumable staging (same disk as devices.db / magnet.db)."""
    env = os.environ.get("INTAKE_CAPTURE_DB", "").strip()
    if env:
        return pathlib.Path(env)
    import resumable
    return resumable.STAGE / "capture.db"


def _db() -> sqlite3.Connection:
    path = db_path()
    if str(path) not in _READY:
        with _INIT:
            if str(path) not in _READY:
                path.parent.mkdir(parents=True, exist_ok=True)
                c = sqlite3.connect(path, timeout=5, isolation_level=None)
                c.execute("PRAGMA journal_mode=WAL")
                c.executescript(_SCHEMA)
                c.close()
                os.chmod(path, 0o600)
                _READY.add(str(path))
    c = sqlite3.connect(path, timeout=5, isolation_level=None)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _say(msg: str) -> None:
    import app
    app.say(f"capture: {msg}")


def _signed_in(email: str | None, level: str | None) -> tuple[str, str | None]:
    import app
    e = (email or "").strip().lower()
    return e, (app._person(e) if e and (level or "").strip().lower() == "full" else None)


def _same_origin(request: Request) -> bool:
    return (request.headers.get("sec-fetch-site") or "").lower() == "same-origin"


def _cors(request: Request) -> dict:
    """CORS headers for a browser-extension origin only (SingleFile's background fetch); nothing for web pages."""
    o = request.headers.get("origin") or ""
    if EXT_ORIGIN.fullmatch(o):
        return {"Access-Control-Allow-Origin": o, "Vary": "Origin",
                "Access-Control-Allow-Headers": "Authorization, Accept, Content-Type",
                "Access-Control-Allow-Methods": "POST", "Access-Control-Max-Age": "600"}
    return {"Vary": "Origin"}


def _answer(request: Request, body: dict, status: int) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={**_cors(request), "Cache-Control": "no-store"})


# --------------------------------------------------------------------------------------------- the helpers' door
@router.options("/capture")
async def capture_preflight(request: Request):
    if not EXT_ORIGIN.fullmatch(request.headers.get("origin") or ""):
        return Response(status_code=403)
    return Response(status_code=204, headers=_cors(request))


async def _html_to_pdf(path: pathlib.Path, name: str, url: str, title: str) -> tuple[bytes, str]:
    """A saved page (SingleFile: one self-contained .html) -> PDF via Paperless's Gotenberg (file:// only, JS off)."""
    import share
    async with httpx.AsyncClient(timeout=180) as c:
        r = await c.post(f"{share.GOTENBERG_HTML}/forms/chromium/convert/html",
                         files={"index.html": ("index.html", path.read_bytes(), "text/html")})
    r.raise_for_status()
    if not title:
        m = re.search(rb"<title[^>]*>(.*?)</title>", path.read_bytes()[:200000], re.I | re.S)
        title = html.unescape(m.group(1).decode("utf-8", "replace")).strip() if m else ""
    stem = title or (re.sub(r"^https?://", "", url).split("/")[0] if url else "") or pathlib.PurePosixPath(name).stem
    return r.content, share._slug(stem, "page") + ".pdf"


class _Disk:
    """A file object for share.process(): .filename + async .read(n), backed by a temp file on disk."""
    def __init__(self, path: pathlib.Path, filename: str):
        self.filename, self._f = filename, path.open("rb")

    async def read(self, n: int = -1) -> bytes:
        return self._f.read(n)

    def close(self) -> None:
        self._f.close()


@router.post("/capture")
async def capture(request: Request, authorization: str | None = Header(default=None)):
    """One capture from a helper (SingleFile, Send to, Shortcut): file(s) and/or a link, filed like a phone share."""
    key = (authorization or "").removeprefix("Bearer ").strip()
    now = time.time()
    row = None
    if KEY_RE.fullmatch(key):
        c = _db()
        try:
            row = c.execute("SELECT person, email, revoked FROM capture_keys WHERE key_hash=?", (_hash(key),)).fetchone()
        finally:
            c.close()
    if not row or row[2] is not None:
        _say("refused: " + ("revoked key" if row else "no or unknown key"))
        return _answer(request, {"ok": False, "message": "This device's Novashare key is missing or turned off. "
                                 "Make a new one on the Novashare capture page."}, 401)
    person, email = row[0], row[1]

    form = await request.form()
    url = str(form.get("url") or "").strip()
    title = str(form.get("title") or "").strip()
    text = str(form.get("text") or "").strip()
    uploads = [f for f in form.getlist("file") + form.getlist("files") if getattr(f, "filename", None)]
    if not uploads and not url and not text:
        return _answer(request, {"ok": False, "message": "Nothing to save: send a file, a link or some text."}, 400)

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="capture-"))
    disks: list[_Disk] = []
    try:
        # bytes to disk first (hash for the duplicate check, and a saved page is printed to PDF)
        h = hashlib.sha256()
        saved: list[tuple[pathlib.Path, str]] = []
        size = 0
        for i, f in enumerate(uploads):
            from app import safe_name
            raw = pathlib.PurePosixPath(f.filename).name
            name = safe_name("captured" if raw in ("", ".", "..") else raw)
            p = tmp / f"{i}-{name}"
            with p.open("wb") as out:
                while chunk := await f.read(1 << 20):
                    h.update(chunk)
                    size += len(chunk)
                    out.write(chunk)
            saved.append((p, name))
        if not saved:
            h.update((url or text).encode())
        digest = h.hexdigest()

        c = _db()
        try:
            if c.execute("SELECT 1 FROM captured WHERE person=? AND digest=? AND at>? AND ok=1",
                         (person, digest, now - DEDUPE_S)).fetchone():
                return _answer(request, {"ok": True, "message": "Already saved a moment ago.", "results": []}, 200)
            if c.execute("SELECT COUNT(*) FROM captured WHERE person=? AND at>?", (person, now - 3600)).fetchone()[0] >= PER_HOUR:
                return _answer(request, {"ok": False, "message": "Too many saves in the last hour. Try again later."}, 429)
            c.execute("UPDATE capture_keys SET last_used=? WHERE key_hash=?", (now, _hash(key)))
        finally:
            c.close()

        # a saved web page -> PDF (Paperless); every other file goes in as it is
        files: list[_Disk] = []
        kind = "link" if not saved else "file"
        for p, name in saved:
            if name.lower().endswith(HTML_EXT):
                kind = "page"
                try:
                    pdf, pdf_name = await _html_to_pdf(p, name, url, title)
                    p.unlink()
                    p = tmp / pdf_name
                    p.write_bytes(pdf)
                    name = pdf_name
                except (httpx.HTTPError, OSError) as e:
                    _say(f"{person} page print failed ({type(e).__name__}); filing the .html as it is")
            d = _Disk(p, name)
            disks.append(d)
            files.append(d)

        import share
        # A saved page already holds what the browser saw, so the link is NOT fetched again by the server (it would
        # get the sign-in page for anything behind a login). The link travels as text only when no file came.
        results = await share.process(email, title, text, "" if files else url, files)
    finally:
        for d in disks:
            d.close()
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    ok = any(r.get("status") not in ("error", "refused") for r in results) and bool(results)
    c = _db()
    try:
        c.execute("INSERT INTO captured(person, digest, at, ok) VALUES (?,?,?,?)", (person, digest, now, int(ok)))
    finally:
        c.close()
    _say(f"{person} {kind} {size // 1024} KB -> " + ", ".join(str(r.get("status")) for r in results))
    import share
    msg = "; ".join(share._plain(r)[:160] for r in results) or "Nothing was saved."
    return _answer(request, {"ok": ok, "message": msg,
                             "results": [{k: r.get(k) for k in ("name", "status", "kind")} for r in results]},
                   200 if ok else 422)


# ----------------------------------------------------------------------------------------- the signed-in page/API
@router.post("/capture/api/keys")
async def new_key(request: Request, x_auth_email: str | None = Header(default=None),
                  x_auth_level: str | None = Header(default=None)):
    if not _same_origin(request):
        return JSONResponse({"error": "same-origin only"}, status_code=403)
    email, person = _signed_in(x_auth_email, x_auth_level)
    if not person:
        return JSONResponse({"error": "not signed in with full access"}, status_code=403)
    try:
        label = str((await request.json()).get("label") or "").strip()[:60]
    except ValueError:
        label = ""
    label = re.sub(r"[\x00-\x1f]", "", label) or "A device"
    key = "ns_" + secrets.token_urlsafe(32)
    now = time.time()
    c = _db()
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT INTO capture_keys(key_hash, person, email, label, created) VALUES (?,?,?,?,?)",
                  (_hash(key), person, email, label, now))
        live = [r[0] for r in c.execute("SELECT key_hash FROM capture_keys WHERE person=? AND revoked IS NULL "
                                        "ORDER BY created DESC", (person,))]
        for old in live[MAX_KEYS:]:
            c.execute("UPDATE capture_keys SET revoked=? WHERE key_hash=?", (now, old))
        c.execute("COMMIT")
    finally:
        c.close()
    _say(f"key made for {person}")
    return JSONResponse({"key": key, "label": label}, headers={"Cache-Control": "no-store"})


@router.get("/capture/api/keys")
async def list_keys(request: Request, x_auth_email: str | None = Header(default=None),
                    x_auth_level: str | None = Header(default=None)):
    if not _same_origin(request):
        return JSONResponse({"error": "same-origin only"}, status_code=403)
    _, person = _signed_in(x_auth_email, x_auth_level)
    if not person:
        return JSONResponse({"error": "not signed in with full access"}, status_code=403)
    c = _db()
    try:
        rows = c.execute("SELECT key_hash, label, created, last_used, revoked FROM capture_keys WHERE person=? "
                         "ORDER BY created DESC LIMIT 50", (person,)).fetchall()
    finally:
        c.close()
    return JSONResponse({"keys": [{"id": r[0][:16], "label": r[1], "created": r[2], "last_used": r[3],
                                   "revoked": r[4]} for r in rows]}, headers={"Cache-Control": "no-store"})


@router.post("/capture/api/keys/{kid}/revoke")
async def revoke_key(kid: str, request: Request, x_auth_email: str | None = Header(default=None),
                     x_auth_level: str | None = Header(default=None)):
    if not _same_origin(request):
        return JSONResponse({"error": "same-origin only"}, status_code=403)
    _, person = _signed_in(x_auth_email, x_auth_level)
    if not person or not re.fullmatch(r"[0-9a-f]{16}", kid):
        return JSONResponse({"error": "not allowed"}, status_code=403)
    c = _db()
    try:
        n = c.execute("UPDATE capture_keys SET revoked=? WHERE person=? AND key_hash LIKE ? AND revoked IS NULL",
                      (time.time(), person, kid + "%")).rowcount
    finally:
        c.close()
    _say(f"key revoked by {person}" if n else f"revoke: nothing matched for {person}")
    return JSONResponse({"revoked": n})




@router.get("/capture/sendto.ps1")
async def sendto_script(x_auth_email: str | None = Header(default=None), x_auth_level: str | None = Header(default=None)):
    """The Windows 'Send to > Novashare' installer. Holds NO key: it asks once and keeps it encrypted for this user."""
    _, person = _signed_in(x_auth_email, x_auth_level)
    if not person:
        return Response("Sign in first.", status_code=403, media_type="text/plain")
    host = os.environ.get("INTAKE_PUBLIC_URL", "https://drop.home.example.net").rstrip("/")
    import capture_sendto
    body = capture_sendto.SCRIPT.replace("@@CAPTURE_URL@@", host + "/capture")
    return Response(body, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="novashare-sendto.ps1"', "Cache-Control": "no-store"})


@router.get("/capture")
async def capture_slash():
    """GET /capture (no slash) -> the page; the page's relative links (api/keys, sendto.ps1) need the slash."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/capture/", status_code=308)


@router.get("/capture/", response_class=HTMLResponse)
async def capture_page(x_auth_email: str | None = Header(default=None), x_auth_level: str | None = Header(default=None)):
    _, person = _signed_in(x_auth_email, x_auth_level)
    if not person:
        return HTMLResponse("<!doctype html><title>Novashare</title><p>Sign in with full access first.</p>", 403)
    import themes
    host = os.environ.get("INTAKE_PUBLIC_URL", "https://drop.home.example.net").rstrip("/")
    name = html.escape(themes.current()["name"])
    cap = html.escape(host + "/capture")
    return HTMLResponse(PAGE.replace("@@NAME@@", name).replace("@@CAPTURE@@", cap)
                        .replace("@@CSS@@", site_assets.css_tag("capture.css"))
                        .replace("@@JS@@", site_assets.js_tag("capture.js")))


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>@@NAME@@: save from anywhere</title>
@@CSS@@</head><body><main>
<h1>Save from anywhere</h1>
<p class="lead">Give each computer or phone its own key once. After that, saving a page, a file or a link is one tap.
Pages you are signed in to are saved as you see them.</p>

<section class="card" aria-labelledby="k-h">
  <h2 id="k-h">1. Make a key for this device</h2>
  <label for="k-label">Device name</label>
  <input id="k-label" maxlength="60" autocomplete="off" placeholder="e.g. Desktop Brave, Work laptop, iPhone">
  <button id="k-make" type="button">Make key</button>
  <div id="k-out" class="hidden" role="status">
    <p><b>Your key</b> (shown once; paste it into the helper below):</p>
    <div class="row"><input id="k-val" readonly aria-label="Your new key"><button id="k-copy" type="button">Copy</button></div>
  </div>
  <p id="k-msg" class="msg" aria-live="polite"></p>
</section>

<section class="card" aria-labelledby="h-desk">
  <h2 id="h-desk">2a. Computer: Chrome, Brave, Edge or Firefox</h2>
  <ol>
    <li>Install the free <b>SingleFile</b> extension from your browser's add-on store.</li>
    <li>Open SingleFile's options, <b>Destination</b>, choose <b>upload to a REST Form API</b>.</li>
    <li>URL: <code>@@CAPTURE@@</code> &middot; Authorization token: your key &middot; File field name:
      <code>file</code> &middot; URL field name: <code>url</code>.</li>
    <li>Click the SingleFile button on any page. It lands in Paperless as a PDF.</li>
  </ol>
  <p class="dim">Magnet links already open Novashare by themselves on this computer.</p>
</section>

<section class="card" aria-labelledby="h-win">
  <h2 id="h-win">2b. Windows files: right-click, Send to, Novashare</h2>
  <ol>
    <li><a href="sendto.ps1">Download the setup script</a> (it holds no key).</li>
    <li>Right-click it, <b>Run with PowerShell</b>, paste your key once. It is kept encrypted for your Windows user.</li>
    <li>Right-click any file, <b>Send to</b>, <b>Novashare</b>.</li>
  </ol>
</section>

<section class="card" aria-labelledby="h-ios">
  <h2 id="h-ios">2c. iPhone or iPad: a Shortcut in the Share menu</h2>
  <ol>
    <li>Open <b>Shortcuts</b>, tap <b>+</b>, name it <b>Novashare</b>, turn on <b>Show in Share Sheet</b>
      (accept Safari web pages, URLs, images, PDFs, files, media).</li>
    <li>Add <b>Make PDF</b> (from Shortcut Input) &mdash; for Safari pages this saves the page as you see it.</li>
    <li>Add <b>Get Contents of URL</b>: URL <code>@@CAPTURE@@</code>, Method <b>POST</b>, Header
      <code>Authorization</code> = <code>Bearer</code> + space + your key, Request Body <b>Form</b>:
      <code>file</code> = PDF (type File), <code>url</code> = Shortcut Input (type Text).</li>
    <li>Add <b>Show Notification</b> with the answer's <code>message</code>. Then Share, Novashare from any app.</li>
  </ol>
</section>

<section class="card" aria-labelledby="h-and">
  <h2 id="h-and">2d. Android</h2>
  <p>Add Novashare to your home screen from Chrome. Then Share, Novashare from any app. No key needed.</p>
</section>

<section class="card" aria-labelledby="h-list">
  <h2 id="h-list">Your keys</h2>
  <ul id="k-list" class="keys"><li class="dim">Loading...</li></ul>
</section>
</main>@@JS@@</body></html>"""

CAPTURE_CSS = """:root{color-scheme:light dark;--bg:#0b0a12;--card:#16141f;--ink:#ece9f5;--dim:#a9a3bd;--accent:#9b7bff;--on:#0b0a12;--line:#2b2740}
@media (prefers-color-scheme:light){:root{--bg:#f6f5fb;--card:#fff;--ink:#1b1830;--dim:#5b5670;--accent:#5b3fd6;--on:#fff;--line:#e2dff0}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:42rem;margin:0 auto;padding:24px 16px 48px}h1{font-size:1.6rem;margin:0 0 6px}.lead,.dim{color:var(--dim)}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;margin:16px 0}
h2{font-size:1.05rem;margin:0 0 10px}label{display:block;font-weight:600;margin:0 0 6px}
input{width:100%;min-height:44px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:inherit}
button{min-height:44px;padding:0 18px;border:0;border-radius:999px;background:var(--accent);color:var(--on);font:600 1rem/1 inherit;cursor:pointer;margin-top:10px}
button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.row{display:flex;gap:8px;align-items:center}.row input{flex:1;min-width:0;font-family:ui-monospace,monospace}.row button{margin:0}
code{font-family:ui-monospace,monospace;font-size:.9em;word-break:break-all}a{color:var(--accent)}ol{padding-left:1.2rem}li{margin:6px 0}
.hidden{display:none}.msg{min-height:1.5em;color:var(--dim)}.keys{list-style:none;padding:0;margin:0}
.keys li{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 0;border-top:1px solid var(--line)}
.keys li:first-child{border-top:0}.keys button{margin:0;background:transparent;color:var(--accent);border:1px solid var(--line)}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}"""

CAPTURE_JS = r"""// capture.js - the 'Save from anywhere' page (T1066). Make / list / revoke this person's capture keys.
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const H = {"Content-Type": "application/json", "X-Novashare": "1"};
  const when = t => t ? new Date(t * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"}) : "never";
  async function list() {
    const ul = $("k-list");
    try {
      const r = await fetch("api/keys", {credentials: "same-origin", headers: H});
      const j = await r.json();
      ul.textContent = "";
      if (!j.keys || !j.keys.length) { const li = document.createElement("li"); li.className = "dim"; li.textContent = "No keys yet."; ul.append(li); return; }
      for (const k of j.keys) {
        const li = document.createElement("li");
        const t = document.createElement("span");
        t.textContent = k.label + " - made " + when(k.created) + ", last used " + when(k.last_used) + (k.revoked ? " (turned off)" : "");
        li.append(t);
        if (!k.revoked) {
          const b = document.createElement("button"); b.type = "button"; b.textContent = "Turn off";
          b.setAttribute("aria-label", "Turn off the key for " + k.label);
          b.onclick = async () => { b.disabled = true; await fetch("api/keys/" + k.id + "/revoke", {method: "POST", credentials: "same-origin", headers: H}); list(); };
          li.append(b);
        }
        ul.append(li);
      }
    } catch (e) { ul.textContent = "Could not load the keys."; }
  }
  $("k-make").onclick = async () => {
    $("k-make").disabled = true; $("k-msg").textContent = "";
    try {
      const r = await fetch("api/keys", {method: "POST", credentials: "same-origin", headers: H, body: JSON.stringify({label: $("k-label").value})});
      const j = await r.json();
      if (!r.ok || !j.key) throw new Error(j.error || "failed");
      $("k-val").value = j.key; $("k-out").classList.remove("hidden"); $("k-val").focus(); $("k-val").select();
      $("k-msg").textContent = "Key made for " + j.label + ". It is not shown again.";
      list();
    } catch (e) { $("k-msg").textContent = "Could not make a key. Sign in again and retry."; }
    $("k-make").disabled = false;
  };
  $("k-copy").onclick = async () => {
    try { await navigator.clipboard.writeText($("k-val").value); $("k-msg").textContent = "Copied."; }
    catch (e) { $("k-val").select(); $("k-msg").textContent = "Select the key and copy it."; }
  };
  list();
})();
"""

site_assets.register("capture.css", lambda: CAPTURE_CSS)
site_assets.register("capture.js", lambda: CAPTURE_JS)
