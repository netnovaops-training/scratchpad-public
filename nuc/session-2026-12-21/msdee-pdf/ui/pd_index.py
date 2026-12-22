#!/usr/bin/env python3
"""pd_index.py (2026-12-21, ticket 1413 part 6): build Mom's search index from her own Paperless on pat.

Runs as the compose service "papers-indexer" (paperless-ngx image: ocrmypdf, poppler, Pillow; host network so it
reaches Paperless on 127.0.0.1:8000; capped 700 MB / 1.5 CPU; nice 15 so printing always wins). Every 2 minutes:
  1. list documents in Mom's Paperless (app token: printdammit-app) that are not in the index yet
  2. download the original -> /papers/files/<doc>/orig.pdf (images/Word: Paperless's PDF version instead)
  3. shrink + OCR: ocrmypdf --skip-text -O2 --jobs 1 -> opt.pdf. Kept only if it opens, has the same page count,
     keeps the text, and is smaller; otherwise opt.pdf = a copy of the original. (Mom's Pi cannot reach the NUC
     Stirling worker -- it has no published port -- and her volume is small, so ocrmypdf does all of hers.)
  4. one row per PAGE: text into FTS5 (porter words + trigram for close spellings), a 600 px WebP per page (was 300 px until 12-21)
  5. details per page by pattern: phone, email, website, opening hours, US street address, ZIP
     (names, categories and "like this" come later from Hermes over pd-mcp; this pass is the free, local one)
Database: /papers/papers.db (SQLite WAL) on the PAT-USB drive; schema below, versioned in schema_version.
Original files are never deleted here (Jason approves deletions; Paperless keeps its own copy too).
Usage: pd_index.py [--once]      Status: written + run 2026-12-21 (see README log).
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PAPERS = Path(os.environ.get("PAPERS", "/papers"))
DB = PAPERS / "papers.db"
FILES = PAPERS / "files"
BASE = os.environ.get("PAPERLESS", "http://127.0.0.1:8000/paperless")
HOST = "msdee.example.com"
TOKEN_FILE = Path(os.environ.get("TOKEN_FILE", "/run/secrets/paperless-app.token"))
EVERY = 120

SCHEMA = """
create table if not exists schema_version(v int);
create table if not exists files(
  id integer primary key,              -- Paperless document id on pat
  title text, name text, created text, tags text, pages int,
  bytes_orig int, bytes_opt int, status text, error text, added text default (datetime('now')));
create table if not exists pages(file_id int, page int, chars int, primary key(file_id, page));
create virtual table if not exists pages_fts using fts5(text, file_id unindexed, page unindexed,
  tokenize='porter unicode61');
create virtual table if not exists pages_tri using fts5(text, file_id unindexed, page unindexed, tokenize='trigram');
create table if not exists details(file_id int, page int, kind text, value text, source text default 'pattern',
  primary key(file_id, page, kind, value));
create table if not exists categories(file_id int, category text, source text, primary key(file_id, category));
create table if not exists related(file_id int, other_id int, why text, source text, primary key(file_id, other_id));
create table if not exists notes(query text, file_id int, page int, note text, made text default (datetime('now')),
  primary key(query, file_id, page));
create table if not exists search_cache(query text primary key, result text, made text default (datetime('now')));
create table if not exists usual_searches(query text primary key, opened int default 0, last text, hidden int default 0);
create table if not exists feedback(id integer primary key, file_id int, page int, kind text, text text,
  made text default (datetime('now')));
create table if not exists versions(file_id int, v int, format text, path text, made_by text, note text,
  made text default (datetime('now')), primary key(file_id, v));
"""

PATTERNS = {
    "phone": re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?[2-9]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"),
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    # 12-21: bare domains too ("mobile.va.gov/app/va-video-connect" on her VA card was missed)
    "website": re.compile(r"\b(?:https?://|www\.)[\w.-]+\.[a-z]{2,}(?:/[\w./?=&%-]*)?"
                          r"|(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:gov|com|org|net|edu|us|info|health)\b(?:/[\w./?=&%-]*)?", re.I),
    # 12-21 (Jason: "include websites and appointment times"): a date WITH a time = an appointment
    "appointment": re.compile(
        r"\b(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
        r"\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?,?\s+(?:at\s+|@\s*|from\s+)?\d{1,2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?(?:\s*(?:-|–|to)\s*\d{1,2}(?::\d{2})?)?\s*(?:[ap]\.?m\.?)\b"
        r"|\b\d{1,2}/\d{1,2}/\d{2,4},?\s+(?:at\s+|@\s*)?\d{1,2}:\d{2}\s*(?:[ap]\.?m\.?)?", re.I),
    # 12-21 (Jason: "weekly, monthly, once or annually"): how often a visit repeats. Only used by Find when an
    # appointment sits on the same page, so "annual income" on a tax page shows nothing by itself.
    "repeat": re.compile(
        r"\b(?:every\s+(?:other\s+)?(?:\d{1,2}\s+)?(?:day|week|month|year)s?|bi-?weekly|weekly|monthly|quarterly"
        r"|annual(?:ly)?|yearly|once\s+a\s+(?:week|month|year)"
        r"|(?:follow[- ]?up|return|come\s+back|recheck|see\s+you)\s+in\s+\d{1,2}\s+(?:week|month|year)s?"
        # food drives etc. (Jason 12-21: "MLK food drives are monthly"): "every 3rd Saturday", "first Tuesday of each month"
        r"|(?:every|each)\s+(?:1st|2nd|3rd|4th|first|second|third|fourth|last)\s+(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day"
        r"(?:\s+of\s+(?:the|each|every)\s+month)?"
        r"|(?:1st|2nd|3rd|4th|first|second|third|fourth|last)\s+(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\s+of\s+(?:each|every)\s+month)\b", re.I),
    "hours": re.compile(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?(?:\s*[-–]\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)"
                        r"[a-z]*\.?)?[:,]?\s*\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?\s*[-–to]+\s*\d{1,2}"
                        r"(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)", re.I),
    "address": re.compile(r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?[A-Z][A-Za-z0-9.' -]{1,40}\s(?:St|Street|Ave|Avenue|Rd|"
                          r"Road|Blvd|Boulevard|Dr|Drive|Ln|Lane|Ct|Court|Way|Pkwy|Parkway|Hwy|Highway|Pl|Place|"
                          r"Cir|Circle|Ter|Terrace)\b\.?(?:,?\s*(?:Suite|Ste|Apt|#)\s*[\w-]+)?(?:,\s*[A-Z][a-zA-Z .]+,"
                          r"?\s*[A-Z]{2}\s*\d{5}(?:-\d{4})?)?"),
    "zip": re.compile(r"\b[A-Z]{2}\s+(\d{5})(?:-\d{4})?\b"),
}


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("pragma journal_mode=wal")
    c.executescript(SCHEMA)
    if not c.execute("select v from schema_version").fetchone():
        c.execute("insert into schema_version values(1)")
    c.commit()
    return c


def api(path, raw=False):
    tok = TOKEN_FILE.read_text().strip()
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"Token {tok}", "Host": HOST,
                                                      "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    return data if raw else json.loads(data)


def sh(*cmd, timeout=3600, ok=(0,)):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode not in ok:
        raise RuntimeError(f"{Path(cmd[0]).name} rc={r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    return r.stdout


def pages_of(p):
    return int(re.search(r"Pages:\s+(\d+)", sh("pdfinfo", str(p))).group(1))


def chars_of(p):
    return len(sh("pdftotext", "-q", str(p), "-"))


def optimize(orig, opt):
    """ocrmypdf --skip-text -O2; keep only if all four checks pass, else copy the original."""
    try:
        sh("nice", "-n", "15", "ocrmypdf", "--skip-text", "--optimize", "2", "--output-type", "pdf", "--jobs", "1",
           "-l", "eng", "-q", str(orig), str(opt))
        sh("qpdf", "--check", str(opt), ok=(0, 3))
        n0, n1 = pages_of(orig), pages_of(opt)
        c0, c1 = chars_of(orig), chars_of(opt)
        if n1 != n0 or c1 < 0.9 * c0 or c1 < 20 * n1 or opt.stat().st_size > 0.97 * orig.stat().st_size:
            if c1 >= 20 * n1 and n1 == n0 and c1 >= 0.9 * c0:
                return "ocr only"          # bigger or equal but gained text: keep it (a scan needs the text)
            raise RuntimeError("checks")
        return "shrunk"
    except Exception:  # noqa: BLE001 - any failure keeps the original bytes
        shutil.copyfile(orig, opt)
        return "original"


def thumbs(opt, folder, n):
    from PIL import Image
    tmp = folder / "tmp"
    tmp.mkdir(exist_ok=True)
    sh("nice", "-n", "15", "pdftoppm", "-r", "90", "-png", str(opt), str(tmp / "p"))   # 600 px cards (12-21)
    for png in sorted(tmp.glob("p-*.png")):
        k = int(png.stem.split("-")[-1])
        im = Image.open(png).convert("RGB")
        im.thumbnail((600, 800))
        im.save(folder / f"p{k}.webp", "WEBP", quality=72, method=4)
        png.unlink()
    tmp.rmdir()


def details(text):
    out = set()
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(text):
            v = re.sub(r"\s+", " ", (m.group(1) if kind == "zip" else m.group(0))).strip(" .,")
            if kind == "phone":
                d = re.sub(r"\D", "", v)[-10:]
                v = f"({d[:3]}) {d[3:6]}-{d[6:]}"
            out.add((kind, v[:200]))
    return out


TAGS = {}


def folder_of(d):
    """12-21: Paperless tag "folder:jason" / "folder:zanetta" puts a paper in that person's folder; none = mom."""
    if not TAGS or any(t not in TAGS for t in d.get("tags") or []):   # 12-21: new tag made since the last load
        TAGS.clear()
        path = "/api/tags/?page_size=200&fields=id,name"
        while path:
            r = api(path)
            TAGS.update({t["id"]: t["name"] for t in r["results"]})
            nxt = r.get("next")
            path = ("/api" + nxt.split("/api", 1)[1]) if nxt else None
    for t in d.get("tags") or []:
        n = TAGS.get(t, "").lower()
        if n.startswith("folder:") and n[7:] in ("mom", "jason", "zanetta"):
            return n[7:]
    return "mom"


def index_doc(c, d):
    did = d["id"]
    folder = FILES / str(did)
    folder.mkdir(parents=True, exist_ok=True)
    orig, opt = folder / "orig.pdf", folder / "opt.pdf"
    is_pdf = (d.get("mime_type") or "").endswith("pdf")
    orig.write_bytes(api(f"/api/documents/{did}/download/" + ("?original=true" if is_pdf else ""), raw=True))
    how = optimize(orig, opt)
    n = pages_of(opt)
    thumbs(opt, folder, n)
    c.execute("delete from pages where file_id=?", (did,))
    c.execute("delete from pages_fts where file_id=?", (did,))
    c.execute("delete from pages_tri where file_id=?", (did,))
    c.execute("delete from details where file_id=? and source='pattern'", (did,))
    for k in range(1, n + 1):
        t = sh("pdftotext", "-q", "-layout", "-f", str(k), "-l", str(k), str(opt), "-")
        c.execute("insert into pages values(?,?,?)", (did, k, len(t)))
        c.execute("insert into pages_fts(text, file_id, page) values(?,?,?)", (t, did, k))
        c.execute("insert into pages_tri(text, file_id, page) values(?,?,?)", (t, did, k))
        for kind, v in details(t):
            c.execute("insert or ignore into details(file_id, page, kind, value) values(?,?,?,?)", (did, k, kind, v))
    c.execute("insert or replace into files(id, title, name, created, tags, pages, bytes_orig, bytes_opt, status) "
              "values(?,?,?,?,?,?,?,?,?)",
              (did, d.get("title"), d.get("original_file_name"), (d.get("created") or "")[:10],
               json.dumps(d.get("tags") or []), n, orig.stat().st_size, opt.stat().st_size, how))
    c.execute("insert or ignore into versions(file_id, v, format, path, made_by, note) values(?,?,?,?,?,?)",
              (did, 1, "pdf", str(opt), "pd_index", how))
    c.execute("create table if not exists folders(file_id integer primary key, folder text not null)")
    c.execute("insert or replace into folders(file_id, folder) values(?,?)", (did, folder_of(d)))
    c.execute("delete from search_cache")      # new paper: cached searches are stale
    c.commit()
    return how, n


def once(c):
    have = {r[0] for r in c.execute("select id from files")}
    path, todo = "/api/documents/?page_size=100&ordering=id&fields=id,title,original_file_name,created,tags,mime_type", []
    while path:
        r = api(path)
        todo += [d for d in r["results"] if d["id"] not in have]
        nxt = r.get("next")
        path = ("/api" + nxt.split("/api", 1)[1]) if nxt else None
    for d in todo:
        t = time.monotonic()
        try:
            how, n = index_doc(c, d)
            print(f"indexed {d['id']} ({n} p, {how}, {time.monotonic() - t:.0f}s)", flush=True)
        except Exception as e:  # noqa: BLE001 - recorded; retried next loop
            c.execute("insert or replace into files(id, title, status, error) values(?,?,?,?)",
                      (d["id"], d.get("title"), "failed", str(e)[:300]))
            c.commit()
            print(f"failed {d['id']}: {str(e)[:200]}", flush=True)
    # failed rows get one retry per loop
    c.execute("delete from files where status='failed' and added < datetime('now', '-10 minutes')")
    c.commit()
    return len(todo)


def redetails(c):
    """Re-run the pattern pass on every indexed page (after a pattern fix); keeps Mom's own fixes (source 'mom')."""
    c.execute("delete from details where source='pattern'")
    n = 0
    for fid, page, text in c.execute("select file_id, page, text from pages_fts").fetchall():
        for kind, v in details(text):
            c.execute("insert or ignore into details(file_id, page, kind, value) values(?,?,?,?)", (fid, page, kind, v))
            n += 1
    c.execute("delete from search_cache")
    c.commit()
    print(f"redetails: {n} details", flush=True)


def main():
    FILES.mkdir(parents=True, exist_ok=True)
    c = db()
    if "--redetails" in sys.argv:
        return redetails(c)
    if "--rethumb" in sys.argv:   # remake every page picture at the current size (12-21: 300 -> 600 px)
        for opt in sorted(FILES.glob("*/opt.pdf")):
            thumbs(opt, opt.parent, 0)
            print(f"rethumb {opt.parent.name}", flush=True)
        return None
    while True:
        try:
            once(c)
        except Exception as e:  # noqa: BLE001 - Paperless restarting etc.; try again next loop
            print(f"loop error: {str(e)[:200]}", flush=True)
        if "--once" in sys.argv:
            break
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
