#!/usr/bin/env python3
"""pdf_shrink_review.py (2026-12-21, ticket 1412): Jason's review page for shrunk PDFs, and the ONLY code that
replaces a library original.

Serves http://127.0.0.1:8797/shrink/ (systemd --user unit pdf-shrink-review). Caddy puts it at
example.com/shrink/ behind forward_auth, Jason's email only. Lists files with status 'shrunk': page-1 picture
before/after, sizes, pages, text kept. Buttons: Approve, Reject, Approve all shown.
Approve (per file, idempotent):
  1. re-hash the original; if it changed since the shrink, the row goes back to 'queued' (nothing replaced)
  2. move the original to ~/shrink-trash/<YYYY-MM-DD>/<same path>  (NOT the NAS #recycle: DSM empties it twice a week)
  3. copy the staged file next to the original as a temp file, fsync, os.replace() it onto the original's name
  4. status 'done'. Trash is purged after 14 days by pdf_shrink_purge (literal path, see README).
Reject: deletes the staged copy only; the original is never touched.
POST needs the X-Auth-Email header Caddy copies from the sign-in, and it must be Jason's (defense in depth).
Usage: python3 pdf_shrink_review.py            Status: written + tested 2026-12-21 (see README log).
"""
import datetime
import hashlib
import html
import json
import os
import shutil
import threading
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HOME = Path("/home/user")
DB = HOME / "shrink" / "state.db"
THUMBS = HOME / "shrink" / "thumbs"
TRASH = HOME / "shrink-trash"
JASON = {"user3@example.com", "user1@example.com"}
PORT = 8797


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("pragma journal_mode=wal")
    return c


LOCK = threading.Lock()


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def approve(c, sha):
    """Swap the staged shrunk copy onto the original; original kept in TRASH. Safe against double clicks:
    the row is claimed first (status shrunk -> approving, one winner), the trash copy is hash-checked before the swap,
    and an existing trash copy is never overwritten (review fix 12-21)."""
    with LOCK:
        if c.execute("update items set status='approving' where sha=? and status='shrunk'", (sha,)).rowcount != 1:
            c.commit()
            return "skip"
        c.commit()
    path, staged = (Path(x) for x in c.execute("select path, staged from items where sha=?", (sha,)).fetchone())
    st0 = path.stat() if path.exists() else None
    if not st0 or sha256(path) != sha:
        c.execute("update items set status='queued', class=null, staged=null, updated=datetime('now') where sha=?",
                  (sha,))
        if staged.exists():
            staged.unlink()
        return "changed"
    dest = TRASH / datetime.date.today().isoformat() / str(path).lstrip("/")
    if dest.exists():
        c.execute("update items set status='shrunk' where sha=?", (sha,))
        return "skip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)          # keep the original first (copy, so a crash never leaves no file)
    st1 = path.stat()
    if sha256(dest) != sha or (st1.st_mtime_ns, st1.st_size) != (st0.st_mtime_ns, st0.st_size):
        dest.unlink()
        c.execute("update items set status='shrunk' where sha=?", (sha,))
        return "changed"
    tmp = path.with_name(f".{path.name}.shrink-tmp")
    shutil.copyfile(staged, tmp)
    with open(tmp, "rb") as f:
        os.fsync(f.fileno())
    os.replace(tmp, path)             # atomic swap onto the same name
    staged.unlink()
    c.execute("update items set status='done', staged=?, updated=datetime('now') where sha=?", (str(dest), sha))
    return "done"


def reject(c, sha):
    row = c.execute("select staged, status from items where sha=?", (sha,)).fetchone()
    if not row or row[1] != "shrunk":
        return "skip"
    if row[0] and Path(row[0]).exists():
        Path(row[0]).unlink()
    c.execute("update items set status='rejected', staged=null, updated=datetime('now') where sha=?", (sha,))
    return "rejected"


PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Shrunk PDFs to check</title><style>
body{{font:16px system-ui;margin:0;padding:16px;background:#111;color:#eee}} h1{{font-size:20px}}
.c{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}}
.i{{background:#1c1c1c;border-radius:10px;padding:10px}} .p{{display:flex;gap:6px}} .p img{{width:50%;background:#fff}}
.n{{font-weight:600;word-break:break-word;margin:6px 0}} .m{{color:#aaa;font-size:14px}}
button{{font:inherit;padding:8px 14px;border-radius:8px;border:0;margin:6px 6px 0 0;cursor:pointer}}
.ok{{background:#2e7d32;color:#fff}} .no{{background:#555;color:#fff}}</style>
<h1>Shrunk PDFs to check ({n} waiting) &middot; saved so far {saved:.2f} GB</h1>
<p class=m>Left = original page 1, right = shrunk. Approve replaces the original (kept 14 days in ~/shrink-trash).</p>
<form method=post><input type=hidden name=all value="{ids}"><button class=ok name=act value=approve_all>Approve all {shown} shown</button></form>
<div class=c>{cards}</div>"""

CARD = """<div class=i><div class=p><img loading=lazy src="thumb/{sha}-a.png" alt="original"><img loading=lazy
src="thumb/{sha}-b.png" alt="shrunk"></div><div class=n>{name}</div><div class=m>{cls} &middot; {pages} pages &middot;
{bi:.1f} MB &rarr; {bo:.1f} MB ({pct:.0f}% smaller) &middot; text {ci} &rarr; {co} chars</div>
<form method=post><input type=hidden name=sha value="{sha}"><button class=ok name=act value=approve>Approve</button>
<button class=no name=act value=reject>Reject</button></form></div>"""


class H(BaseHTTPRequestHandler):
    def who(self):
        return (self.headers.get("X-Auth-Email") or "").lower()

    def send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.who() not in JASON:
            return self.send(403, "Jason only")
        u = urlparse(self.path)
        if "/thumb/" in u.path:
            name = u.path.rsplit("/", 1)[-1]
            p = THUMBS / name
            if not name.endswith(".png") or "/" in name or ".." in name or not p.is_file():
                return self.send(404, "no")
            return self.send(200, p.read_bytes(), "image/png")
        if u.path.endswith("/api/report"):
            c = db()
            rows = c.execute("select status, count(*), sum(bytes_in), sum(bytes_out) from items group by 1").fetchall()
            return self.send(200, json.dumps(rows), "application/json")
        c = db()
        rows = c.execute("select sha, path, class, pages, bytes_in, bytes_out, chars_in, chars_out from items "
                         "where status='shrunk' order by bytes_in - bytes_out desc limit 60").fetchall()
        n = c.execute("select count(*) from items where status='shrunk'").fetchone()[0]
        saved = c.execute("select coalesce(sum(bytes_in-bytes_out),0) from items where status='done'").fetchone()[0]
        cards = "".join(CARD.format(sha=r[0], name=html.escape(Path(r[1]).name), cls=r[2], pages=r[3],
                                    bi=r[4] / 1e6, bo=r[5] / 1e6, pct=100 * (1 - r[5] / r[4]), ci=r[6], co=r[7])
                        for r in rows)
        self.send(200, PAGE.format(n=n, saved=saved / 1e9, ids=",".join(r[0] for r in rows), shown=len(rows),
                                   cards=cards))

    def do_POST(self):
        if self.who() not in JASON:
            return self.send(403, "Jason only")
        origin = self.headers.get("Origin")   # CSRF (review fix 12-21): a form post from this page only
        if not origin or urlparse(origin).netloc != self.headers.get("Host", ""):
            return self.send(403, "bad origin")
        n = max(0, min(int(self.headers.get("Content-Length") or 0), 100_000))
        f = parse_qs(self.rfile.read(n).decode())
        act = (f.get("act") or [""])[0]
        c = db()
        if act == "approve_all":
            shas = [s for s in (f.get("all") or [""])[0].split(",") if len(s) == 64]
            for s in shas:
                approve(c, s)
                c.commit()
        elif act in ("approve", "reject"):
            s = (f.get("sha") or [""])[0]
            if len(s) == 64 and all(ch in "0123456789abcdef" for ch in s):
                (approve if act == "approve" else reject)(c, s)
                c.commit()
        self.send_response(303)
        self.send_header("Location", ".")
        self.end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
