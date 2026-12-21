"""magnet_handler.py - desktop: clicking ANY magnet link sends it straight into Novashare (T1063, 2026-11-28).

Jason, 2026-11-28: "just like it works on the mobile portal, no extra steps, automation and no extra steps for the
user. The back end takes care of all the steps." On a phone the Share menu already does this (share.py /share).
On a desktop there is no Share menu, so the browser itself is told "open magnet: links with Novashare".

HOW IT WORKS
1. The Drop page loads /assets/magnet.js (desktop browsers that have navigator.registerProtocolHandler only).
   It asks POST /magnet/api/key for a per-browser handler key, then registers
       magnet: -> https://<drop>/magnet?k=<key>&u=%s
   The browser shows its own one-time "Allow" bubble; that is the only step a person ever sees, once per browser.
2. From then on a click on a magnet link anywhere opens GET /magnet. Caddy's forward_auth has already signed the
   person in (or sends them through sign-in and back). The magnet goes through the SAME code as a phone share
   (torrent.handle_magnet): Jason's go to qBittorrent on the Pi behind the Proton VPN, saved to the NAS share
   Downloads/Torrents/; anyone else's are held for Jason. The result page is the same one the phone sees.

WHY A KEY IN THE URL (the one design decision that matters)
A protocol-handler click is a cross-site top-level navigation: Sec-Fetch-Site is "cross-site" and the sign-in
cookie is sent (SameSite=Lax). So is a plain link that ANY web page could put on drop.../magnet?u=magnet:...
Without something only the registered handler knows, any site could make a signed-in visitor's NUC download a
torrent of its choosing (bandwidth, and content Jason never chose, on his VPN account and NAS). The per-browser
key is that something: it lives only in the browser's handler setting, is stored here only as a SHA-256 hash, is
tied to one person, and a key alone does nothing without that person's sign-in. No key, wrong person, or a
revoked key = nothing is sent (the page says why; magnet.js quietly re-registers next time the Drop page opens).

GUARDS: X-Auth-Email from Caddy (the only identity), X-Auth-Level "full"; at most MAX_KEYS live keys per person
(oldest revoked); the same torrent (info-hash) within DEDUPE_S is answered "already sent" (refresh / back button
never adds twice); at most PER_HOUR magnets per person; a failed send keeps the magnet in .failed with a WHY.txt
(never dropped, same as /share). Logs: person id, outcome, first 8 characters of the info-hash; never the key,
never the full link (it can carry a file name).
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import re
import secrets
import sqlite3
import tempfile
import threading
import time

from fastapi import APIRouter, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse

import site_assets
import torrent

router = APIRouter()

MAX_KEYS = int(os.environ.get("INTAKE_MAGNET_KEYS_MAX", "10"))
PER_HOUR = int(os.environ.get("INTAKE_MAGNET_PER_HOUR", "60"))
DEDUPE_S = 600
KEY_RE = re.compile(r"[A-Za-z0-9_-]{43}")          # secrets.token_urlsafe(32)
BTIH_RE = re.compile(r"xt=urn:bt(?:ih|mh):([A-Za-z0-9]+)", re.I)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS handler_keys (
  key_hash   TEXT PRIMARY KEY,
  person     TEXT NOT NULL,
  created    REAL NOT NULL,
  last_used  REAL,
  ua         TEXT NOT NULL DEFAULT '',
  revoked    REAL
);
CREATE INDEX IF NOT EXISTS handler_keys_person ON handler_keys(person, revoked);
CREATE TABLE IF NOT EXISTS sent (
  person   TEXT NOT NULL,
  infohash TEXT NOT NULL,
  at       REAL NOT NULL,
  status   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sent_person_at ON sent(person, at);
"""
_INIT = threading.Lock()
_READY: set[str] = set()


def db_path() -> pathlib.Path:
    """INTAKE_MAGNET_DB, else magnet.db beside the resumable staging (same disk as devices.db, never a library)."""
    env = os.environ.get("INTAKE_MAGNET_DB", "").strip()
    if env:
        return pathlib.Path(env)
    import resumable
    return resumable.STAGE / "magnet.db"


def _db() -> sqlite3.Connection:
    """A fresh autocommit connection; the schema is made on first use (importing this module opens nothing)."""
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
    app.say(f"magnet: {msg}")


def _who(email: str | None, level: str | None) -> tuple[str, str | None]:
    """(email, person) from the gate's headers; person None = unknown sign-in."""
    import app
    e = (email or "").strip().lower()
    return e, (app._person(e) if e and (level or "").strip().lower() == "full" else None)


def _infohash(magnet: str) -> str:
    m = BTIH_RE.search(magnet)
    return m.group(1).lower() if m else hashlib.sha256(magnet.encode()).hexdigest()


def _page(results: list[dict], status: int = 200) -> HTMLResponse:
    """The same result page a phone share shows, with the site's strict headers and no Referer (the key is in our URL)."""
    import share
    return HTMLResponse(share._page(results), status_code=status, headers=dict(site_assets.SITE_HEADERS))


@router.post("/magnet/api/key")
async def new_key(request: Request, x_auth_email: str | None = Header(default=None),
                  x_auth_level: str | None = Header(default=None)):
    """Mint this browser's handler key. Same-origin only (the gatekeeper also refuses cross-site writes)."""
    if (request.headers.get("sec-fetch-site") or "").lower() != "same-origin":
        return JSONResponse({"error": "same-origin only"}, status_code=403)
    email, person = _who(x_auth_email, x_auth_level)
    if not person:
        return JSONResponse({"error": "not signed in with full access"}, status_code=403)
    key = secrets.token_urlsafe(32)
    ua = (request.headers.get("user-agent") or "")[:120]
    now = time.time()
    c = _db()
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT INTO handler_keys(key_hash, person, created, ua) VALUES (?,?,?,?)", (_hash(key), person, now, ua))
        live = [r[0] for r in c.execute(
            "SELECT key_hash FROM handler_keys WHERE person=? AND revoked IS NULL ORDER BY created DESC", (person,))]
        for old in live[MAX_KEYS:]:                     # keep the newest MAX_KEYS browsers
            c.execute("UPDATE handler_keys SET revoked=? WHERE key_hash=?", (now, old))
        c.execute("COMMIT")
    finally:
        c.close()
    _say(f"handler key made for {person}")
    return JSONResponse({"key": key}, headers={"Cache-Control": "no-store"})


@router.get("/magnet")
async def open_magnet(request: Request, k: str = "", u: str = "", x_auth_email: str | None = Header(default=None),
                      x_auth_level: str | None = Header(default=None)):
    """A click on a magnet link (via the registered handler): send it like a phone share, no questions."""
    email, person = _who(x_auth_email, x_auth_level)
    if not person:
        return _page([{"name": "magnet link", "status": "refused",
                       "why": "Sign in to Novashare with full access first."}], 403)
    magnet = torrent.find_magnet(u or "")
    if not magnet:
        return _page([{"name": "link", "status": "refused", "why": "That was not a magnet link."}], 400)
    now = time.time()
    c = _db()
    try:
        row = c.execute("SELECT person, revoked FROM handler_keys WHERE key_hash=?",
                        (_hash(k),)).fetchone() if KEY_RE.fullmatch(k or "") else None
        if not row or row[0] != person or row[1] is not None:
            _say(f"refused for {person}: {'no key' if not row else 'revoked' if row[1] else 'other person'}")
            return _page([{"name": "magnet link", "status": "refused",
                           "why": "This browser's magnet setting is out of date, so nothing was sent. Open Novashare "
                                  "once and it renews itself; then click the magnet link again."}], 403)
        ih = _infohash(magnet)
        if c.execute("SELECT 1 FROM sent WHERE person=? AND infohash=? AND at>? AND status IN ('queued','held')",
                     (person, ih, now - DEDUPE_S)).fetchone():
            return _page([{"name": "magnet link", "status": "queued", "kind": "torrent",
                           "why": "Already sent a moment ago; it is not added twice."}])
        if c.execute("SELECT COUNT(*) FROM sent WHERE person=? AND at>?", (person, now - 3600)).fetchone()[0] >= PER_HOUR:
            return _page([{"name": "magnet link", "status": "refused",
                           "why": "Too many magnet links in the last hour. Try again later."}], 429)
        c.execute("UPDATE handler_keys SET last_used=? WHERE key_hash=?", (now, _hash(k)))
    finally:
        c.close()

    from starlette.concurrency import run_in_threadpool
    details: list[dict] = []
    row_out = await run_in_threadpool(torrent.handle_magnet, magnet, email, details)
    results = [row_out]
    if row_out.get("status") == "error":
        # Same rule as /share: a failed item is kept for Jason with a WHY.txt, never dropped.
        from resumable import keep_failed
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="magnet-"))
        (tmp / "link.magnet").write_text(magnet + "\n")
        if keep_failed(tmp, email, "magnet link", results + details):
            results.append({"name": "-", "status": "kept", "why": "not sent; kept safe on the server for Jason"})
    c = _db()
    try:
        c.execute("INSERT INTO sent(person, infohash, at, status) VALUES (?,?,?,?)",
                  (person, ih, now, str(row_out.get("status"))))
    finally:
        c.close()
    _say(f"{person} {row_out.get('status')} {ih[:8]}")
    return _page(results)


MAGNET_JS = r"""// magnet.js - T1063: on a desktop browser, make magnet: links open Novashare (one-time browser "Allow").
// Phones use the Share menu instead (registerProtocolHandler does not exist on Android Chrome or iOS Safari).
(function () {
  "use strict";
  if (typeof navigator.registerProtocolHandler !== "function") return;
  var FLAG = "ns-magnet-v1";
  var last = 0;
  try { last = Number(localStorage.getItem(FLAG) || 0); } catch (e) { /* storage off: register every visit */ }
  if (Date.now() - last < 7 * 864e5) return;          // re-register weekly, so a revoked key heals itself
  fetch("/magnet/api/key", {method: "POST", credentials: "same-origin", headers: {"X-Novashare": "1"}})
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) {
      if (!j || !j.key) return;
      try {
        navigator.registerProtocolHandler("magnet", location.origin + "/magnet?k=" + encodeURIComponent(j.key) + "&u=%s");
        try { localStorage.setItem(FLAG, String(Date.now())); } catch (e) { /* fine */ }
      } catch (e) { /* the browser refused; nothing else to do */ }
    })
    .catch(function () { /* offline: try next visit */ });
})();
"""

site_assets.register("magnet.js", lambda: MAGNET_JS)
