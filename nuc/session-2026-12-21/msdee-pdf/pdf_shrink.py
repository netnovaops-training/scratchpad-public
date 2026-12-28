#!/usr/bin/env python3
"""pdf_shrink.py (2026-12-21, ticket 1412): shrink + OCR every library PDF, never losing an original.

Runs INSIDE the throwaway runner container (paperless-ngx image: ocrmypdf, qpdf, poppler) started by
~/shrink/pdf_shrink.sh; host paths are mounted at the SAME paths, so the DB holds real host paths. The Stirling
worker ("stirling-worker", login off, no published port, internal network "shrink-net") does text/mixed files.

Engine per class (bake-off 12-21, README): text + mixed -> Stirling OCR(skip-text) + compress level 5;
scan -> ocrmypdf --skip-text -O3. broken / encrypted -> left alone, flagged.
A shrunk copy goes to ~/shrink/staged/<sha>.pdf ONLY. Nothing in the library is touched here: the original is
replaced later by pdf_shrink_apply.py, and only after Jason approves it on the review page.
Checks (all four, else status failed/no_gain): qpdf --check ok; same page count; text kept (>= 90% of the
original's characters, and a scan must come out with text); at least 5% smaller.
Commands:
  pdf_shrink.py scan                    walk the roots, add new files (key = sha256; re-runs skip known files)
  pdf_shrink.py run [--limit N] [--class text|mixed|scan]   shrink queued files, text first, then mixed, then scan
  pdf_shrink.py report                  counts + GB saved
Status: written + tested 2026-12-21 (see README log).
"""
import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

HOME = Path("/home/user")
DB = HOME / "shrink" / "state.db"
STAGED = HOME / "shrink" / "staged"
THUMBS = HOME / "shrink" / "thumbs"
ROOTS = [HOME / "documents", Path("/mnt/vault/drive/ebooks"), Path("/mnt/vault/drive/CompTIA Certifications"),
         Path("/mnt/vault/drive/Os's and Programins")]
STIRLING = os.environ.get("STIRLING", "http://stirling-worker:8080")
TIMEOUT = 1800
ORDER = {"text": 0, "mixed": 1, "scan": 2}

SCHEMA = """
create table if not exists items(
  sha text primary key, path text not null, source text not null default 'lib',
  class text, pages int, chars_in int, imgs int, bytes_in int,
  status text not null default 'queued',      -- queued|shrunk|no_gain|failed|skipped|approved|rejected|done
  engine text, seconds real, bytes_out int, chars_out int, staged text, error text,
  added text default (datetime('now')), updated text);
create index if not exists items_status on items(status);
"""


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("pragma journal_mode=wal")
    c.executescript(SCHEMA)
    return c


def sh(*cmd, timeout=TIMEOUT, ok=(0,)):
    """Run a tool; return stdout; raise with the tool's own error text so failures are readable."""
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode not in ok:
        raise RuntimeError(f"{Path(cmd[0]).name} rc={r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    return r.stdout


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def info(p):
    """(pages, encrypted) from pdfinfo."""
    out = sh("pdfinfo", str(p), timeout=120)
    pages = int(re.search(r"Pages:\s+(\d+)", out).group(1))
    return pages, bool(re.search(r"Encrypted:\s+yes", out))


def nchars(p):
    return len(sh("pdftotext", "-q", str(p), "-", timeout=600))


def classify(p):
    """text | mixed | scan | broken | encrypted, plus the numbers the checks compare against."""
    try:
        # rc 3 = warnings only (file still opens and converts). First run 12-21 counted those as broken: 260 files.
        sh("qpdf", "--check", str(p), timeout=600, ok=(0, 3))
    except Exception:
        return {"class": "broken"}
    pages, enc = info(p)
    if enc:
        return {"class": "encrypted", "pages": pages}
    chars = nchars(p)
    imgs = max(0, len(sh("pdfimages", "-list", str(p), timeout=600).splitlines()) - 2)
    cls = "scan" if chars < 30 * pages else ("text" if imgs == 0 else "mixed")
    return {"class": cls, "pages": pages, "chars_in": chars, "imgs": imgs}


def cmd_scan():
    c = db()
    known = {r[0] for r in c.execute("select path from items")}
    added = 0
    for root in ROOTS:
        for p in root.rglob("*"):
            if p.suffix.lower() != ".pdf" or not p.is_file() or "/." in str(p) or str(p) in known:
                continue
            h = sha256(p)
            if c.execute("select 1 from items where sha=?", (h,)).fetchone():
                continue          # same bytes already queued under another path (duplicate copy)
            c.execute("insert into items(sha, path, bytes_in) values(?,?,?)", (h, str(p), p.stat().st_size))
            added += 1
            if added % 100 == 0:
                c.commit()
    c.commit()
    print(f"scan: {added} new files")


def post(path, src, fields, dst):
    """multipart POST to the Stirling worker; the reply must be a PDF."""
    b = uuid.uuid4().hex
    head = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields.items())
    head += (f'--{b}\r\nContent-Disposition: form-data; name="fileInput"; filename="in.pdf"\r\n'
             "Content-Type: application/pdf\r\n\r\n").encode()
    body = head + Path(src).read_bytes() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(STIRLING + path, body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise RuntimeError(f"stirling {path}: non-PDF reply ({len(data)} bytes)")
    Path(dst).write_bytes(data)


def shrink(src, cls, dst):
    if cls == "scan":
        sh("ocrmypdf", "--skip-text", "--optimize", "3", "--output-type", "pdf", "--jobs", "4", "-l", "eng", "-q",
           str(src), str(dst))
        return "ocrmypdf-O3"
    mid = str(dst) + ".ocr.pdf"
    try:
        post("/api/v1/misc/ocr-pdf", src, {"languages": "eng", "ocrType": "skip-text", "ocrRenderType": "sandwich"},
             mid)
        post("/api/v1/misc/compress-pdf", mid, {"optimizeLevel": "5"}, dst)
    finally:
        if os.path.exists(mid):
            os.remove(mid)
    return "stirling-L5"


def thumbs(sha, a, b):
    """Page-1 pictures (before/after) for the review page."""
    THUMBS.mkdir(parents=True, exist_ok=True)
    for tag, p in (("a", a), ("b", b)):
        sh("pdftoppm", "-r", "60", "-f", "1", "-l", "1", "-singlefile", "-png", str(p), str(THUMBS / f"{sha}-{tag}"),
           timeout=300)


def cmd_run(limit, only):
    STAGED.mkdir(parents=True, exist_ok=True)
    c = db()
    # classify anything not yet classified
    for sha, path in c.execute("select sha, path from items where status='queued' and class is null").fetchall():
        try:
            k = classify(path)
        except Exception as e:  # noqa: BLE001 - recorded per file, run continues
            k = {"class": "broken", "error": str(e)[:300]}
        st = "queued" if k["class"] in ORDER else "skipped"
        c.execute("update items set class=?, pages=?, chars_in=?, imgs=?, status=?, error=?, updated=datetime('now') "
                  "where sha=?", (k["class"], k.get("pages"), k.get("chars_in"), k.get("imgs"), st, k.get("error"),
                                  sha))
        c.commit()
    q = "select sha, path, class, pages, chars_in, bytes_in from items where status='queued' and class in " \
        "('text','mixed','scan')"
    rows = c.execute(q).fetchall()
    rows = [r for r in rows if not only or r[2] == only]
    rows.sort(key=lambda r: (ORDER[r[2]], r[5]))      # text first, small first
    done = 0
    for sha, path, cls, pages, chars_in, bytes_in in rows[:limit]:
        free = shutil.disk_usage(STAGED).free
        if free < 3 * bytes_in + (5 << 30):
            print("stop: not enough free disk for", path)
            break
        dst = STAGED / f"{sha}.pdf"
        t = time.monotonic()
        status, err, engine, bout, cout = "failed", None, None, None, None
        try:
            if sha256(path) != sha:
                raise RuntimeError("original changed since scan")
            engine = shrink(path, cls, dst)
            sh("qpdf", "--check", str(dst), timeout=600, ok=(0, 3))
            p2, _ = info(dst)
            cout, bout = nchars(dst), dst.stat().st_size
            if p2 != pages:
                raise RuntimeError(f"page count {p2} != {pages}")
            if cls == "scan" and cout < 20 * pages:
                raise RuntimeError("scan came out without text")
            if cls != "scan" and cout < 0.9 * chars_in:
                raise RuntimeError(f"text lost: {cout} < 90% of {chars_in}")
            status = "shrunk" if bout <= 0.95 * bytes_in else "no_gain"
            if status == "shrunk":
                thumbs(sha, path, dst)
        except Exception as e:  # noqa: BLE001 - recorded per file, run continues
            err = str(e)[:300]
        if status != "shrunk" and dst.exists():
            dst.unlink()
        c.execute("update items set status=?, engine=?, seconds=?, bytes_out=?, chars_out=?, staged=?, error=?, "
                  "updated=datetime('now') where sha=?",
                  (status, engine, round(time.monotonic() - t, 1), bout, cout,
                   str(dst) if status == "shrunk" else None, err, sha))
        c.commit()
        done += 1
        print(f"{status:8} {cls:5} {bytes_in >> 10:>8}K -> {(bout or 0) >> 10:>8}K  {Path(path).name[:60]}"
              + (f"  ({err})" if err else ""), flush=True)
    print(f"run: {done} processed")


def cmd_report():
    c = db()
    for row in c.execute("select status, class, count(*), sum(bytes_in), sum(bytes_out) from items "
                         "group by status, class order by status, class"):
        st, cl, n, bi, bo = row
        print(f"{st:9} {cl or '-':9} {n:6}  in {(bi or 0) / 1e9:6.2f} GB  out {(bo or 0) / 1e9:6.2f} GB")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "scan":
        cmd_scan()
    elif a[0] == "run":
        lim = int(a[a.index("--limit") + 1]) if "--limit" in a else 10 ** 9
        cls = a[a.index("--class") + 1] if "--class" in a else None
        cmd_run(lim, cls)
    elif a[0] == "report":
        cmd_report()
    else:
        sys.exit(__doc__)
