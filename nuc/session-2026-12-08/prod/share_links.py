"""share_links.py - 7-day share links for ticket PDFs (2026-12-08, Jason picked "Expiring link").

The owner's ticket app makes a link (create), lists the live ones (active) and stops one (revoke). The public
service pdf_share.py only calls find(token). Design:
  - The token is 32 URL-safe random chars (secrets.token_urlsafe(24)). It is shown ONCE to Jason and never stored:
    ~/ticket-stats/share-links.json keeps sha256(token) only, so a copy of the file cannot open any link.
  - The PDF is a FROZEN copy made at share time in share mode (no "Your notes", no "Asked Hermes"), saved as
    ~/ticket-stats/shared/<hash>.pdf (0600). Later edits to the ticket never reach a link already sent.
  - A link ends after DAYS, or when revoked; its file goes to the NUC trash (trash-put, restorable) on revoke or by
    clean() (hourly cron). find() refuses an ended link even before clean() runs.
  - One writer at a time (fcntl lock on the json); the public side reads only.
OUTCOME 2026-12-08: see D:\\scratchpad\\nuc\\session-2026-12-08\\prod\\README.md (tests in test_share_links.py)."""
import contextlib
import datetime as dt
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
from pathlib import Path

H = Path.home()
STORE = Path(os.environ.get("SHARE_STORE", H / "ticket-stats/share-links.json"))
DIR = Path(os.environ.get("SHARE_DIR", H / "ticket-stats/shared"))
DAYS = 7
SITE = "https://example.com/ticket-pdf/"   # 12-08: /s/ is taken (recipe share app, :8087)
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{32}")


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


@contextlib.contextmanager
def _locked():
    STORE.parent.mkdir(parents=True, exist_ok=True)
    with open(STORE.with_suffix(".lock"), "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _load():
    try:
        return json.loads(STORE.read_text())
    except (OSError, ValueError):
        return {}


def _save(d):
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    os.chmod(tmp, 0o600)
    os.replace(tmp, STORE)


def _live(e, now=None):
    return not e.get("revoked") and dt.datetime.fromisoformat(e["expires"]) > (now or _now())


def create(tid, pdf_bytes):
    """New link for ticket No. tid with this (share-mode) PDF -> {url, id, expires}. The url holds the token."""
    if not pdf_bytes.startswith(b"%PDF"):
        raise ValueError("not a PDF")
    token = secrets.token_urlsafe(24)
    h = _hash(token)
    DIR.mkdir(parents=True, exist_ok=True)
    f = DIR / f"{h}.pdf"
    f.write_bytes(pdf_bytes)
    os.chmod(f, 0o600)
    now = _now()
    e = {"tid": int(tid), "created": now.isoformat(timespec="seconds"),
         "expires": (now + dt.timedelta(days=DAYS)).isoformat(timespec="seconds"), "revoked": False}
    with _locked():
        d = _load()
        d[h] = e
        _save(d)
    return {"url": SITE + token, "id": h[:12], "expires": e["expires"]}


def active(tid):
    """Live links of ticket tid, newest first: [{id, created, expires}] (no token: it is not stored)."""
    now = _now()
    return sorted(({"id": h[:12], "created": e["created"], "expires": e["expires"]}
                   for h, e in _load().items() if e.get("tid") == int(tid) and _live(e, now)),
                  key=lambda x: x["created"], reverse=True)


def _trash(h):
    f = DIR / f"{h}.pdf"
    if f.exists():
        subprocess.run(["trash-put", str(f)], check=False, timeout=30)


def revoke(tid, short_id):
    """Stop link short_id (the 12-char id from active()) of ticket tid. -> True if one was stopped."""
    if not re.fullmatch(r"[0-9a-f]{12}", short_id or ""):
        return False
    with _locked():
        d = _load()
        hit = [h for h, e in d.items() if h.startswith(short_id) and e.get("tid") == int(tid) and not e.get("revoked")]
        for h in hit:
            d[h]["revoked"] = True
        _save(d)
    for h in hit:
        _trash(h)
    return bool(hit)


def find(token):
    """Public side: -> ("ok", Path, tid) | ("gone", None, None) for an ended link | ("none", None, None)."""
    if not TOKEN_RE.fullmatch(token or ""):
        return "none", None, None
    h = _hash(token)
    d = _load()
    key = next((k for k in d if hmac.compare_digest(k, h)), None)   # constant-time compare per entry
    if key is None:
        return "none", None, None
    e = d[key]
    f = DIR / f"{key}.pdf"
    if not _live(e) or not f.exists():
        return "gone", None, None
    return "ok", f, e["tid"]


def clean():
    """Hourly: trash the files of ended links; drop entries ended more than 30 days ago. -> files trashed."""
    now, n = _now(), 0
    with _locked():
        d = _load()
        for h, e in list(d.items()):
            if not _live(e, now) and (DIR / f"{h}.pdf").exists():
                _trash(h)
                n += 1
            if dt.datetime.fromisoformat(e["expires"]) < now - dt.timedelta(days=30):
                del d[h]
        _save(d)
    return n


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--clean"]:
        print(dt.datetime.now().strftime("%F %T"), "share_links clean: trashed", clean())
