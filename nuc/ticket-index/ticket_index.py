#!/usr/bin/env python3
"""ticket_index.py - one SQLite full-text index over everything known about each ticket (P2-API-one-sqlite-search-index-tickets-summaries, 2026-12-08).

Jason 12-08: "easier to store, find, search and manage". The ticket .md files stay the source of truth (git history);
this file is a DERIVED index, rebuilt from scratch, never edited by hand and never written back to the tickets.

Sources (one row per ticket per kind):
  ticket    ~/nuc-homelab/tickets/*.md and tickets/closed/*.md (tickets_lib.all_tickets(closed=True))
  brief     ~/ticket-stats/brief/<ID>.json      summary / done / left / test / keywords (ticket_brief.py)
  resolved  ~/ticket-stats/resolved/<ID>.json   fixed / not_fixed (ticket_resolved.py)
  notes     ~/ticket-stats/legacy/notes.json    work-session notes per ticket name (PRIVATE: mode 600 file)
Index: ~/ticket-stats/search.db, mode 600 (it holds the private notes), outside the git repo. Table docs + FTS5
docs_fts (title, body), bm25 ranking with the title weighted 5x.

Build: written to search.db.tmp, then os.replace() -> readers never see half a DB; a crash keeps the old one.
One build at a time (flock on search.db.lock). A source file that does not parse is skipped and counted, never fatal.
search() rebuilds first when the index is missing or older than MAX_AGE (no cron line needed: earlier crontab edits
were refused by Claude Code auto mode, see autopilot-skip.txt).

CLI:
  ticket_index.py build                 -> one line: counts per kind, skipped, ms
  ticket_index.py search WORDS [--status Open] [--env NUC] [--kind brief] [-n 20] [--json]
  ticket_index.py stats
Python (for the ticket MCP, P2-API-ticket-mcp-write-tools-usable-away): search(q, status=, env=, kinds=, limit=).
User words never reach FTS5 syntax: each word is quoted, so "a OR b", quotes, NEAR, * are plain text (no
"fts5: syntax error" on odd input).
OUTCOME 2026-12-08: see the ticket's History (autopilot build note) for the real-data run.
"""
import argparse
import fcntl
import json
import os
import pathlib
import re
import sqlite3
import sys
import time

H = pathlib.Path.home()
BIN = pathlib.Path(__file__).resolve().parent
STATS = pathlib.Path(os.environ.get("TICKET_STATS", str(H / "ticket-stats")))
DB = STATS / "search.db"
MAX_AGE = 600            # seconds; the 10-minute brief cron is the slowest source
NOTE_MAX = 20000         # characters of work notes kept per ticket (the biggest are skill-text dumps)
KINDS = ("ticket", "brief", "resolved", "notes")

SCHEMA = """
CREATE TABLE docs (id INTEGER PRIMARY KEY, name TEXT NOT NULL, num TEXT, kind TEXT NOT NULL, status TEXT, pri TEXT,
                   cat TEXT, env TEXT, closed INTEGER NOT NULL, title TEXT, body TEXT, UNIQUE (name, kind));
CREATE INDEX docs_status ON docs (status);
CREATE VIRTUAL TABLE docs_fts USING fts5 (title, body, content='docs', content_rowid='id', tokenize='unicode61');
CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
"""


def _load_json(p, skipped):
    """Parsed JSON of p, or None (counted in skipped) when it is missing or broken."""
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        skipped.append(str(p))
        return None


def _text(d, keys):
    """The listed fields of a brief/resolved dict joined as 'key: value' lines (lists flattened, empties dropped)."""
    out = []
    for k in keys:
        v = d.get(k)
        if isinstance(v, list):
            v = ", ".join(map(str, v))
        if v:
            out.append(f"{k}: {v}")
    return "\n".join(out)


def _notes_text(entries):
    """Work notes of one ticket as text. Skill-instruction dumps ('Base directory for this skill: ...') are dropped:
    they are the same pages for every ticket and would match every search for words like 'test'."""
    out = []
    for e in entries or []:
        if isinstance(e, (list, tuple)) and len(e) == 2:
            role, txt = e
            if str(txt).startswith("Base directory for this skill"):
                continue
            out.append(f"{role}: {txt}")
    return "\n".join(out)[:NOTE_MAX]


def collect(stats_dir=STATS):
    """All rows to index: (name, num, kind, status, pri, cat, env, closed, title, body) + skipped file list."""
    sys.path.insert(0, str(BIN))
    import tickets_lib as tl
    rows, skipped = [], []
    notes = _load_json(stats_dir / "legacy/notes.json", skipped) or {}
    for t in tl.all_tickets(closed=True):
        f, name = t["fields"], t["name"]
        num = (f.get("ID") or "").strip()
        meta = (f.get("Status", ""), name[:2], name.split("-")[1] if name.count("-") >= 2 else "",
                f.get("Target Device / Env", ""), 1 if t["closed"] else 0)
        title = f.get("Title", "")
        rows.append((name, num, "ticket", *meta, title, t["text"]))
        if num.isdigit():
            b = stats_dir / "brief" / f"{num}.json"
            if b.exists() and (d := _load_json(b, skipped)) is not None:
                rows.append((name, num, "brief", *meta, title, _text(d, ("summary", "done", "left", "test", "keywords"))))
            r = stats_dir / "resolved" / f"{num}.json"
            if r.exists() and (d := _load_json(r, skipped)) is not None:
                rows.append((name, num, "resolved", *meta, title, _text(d, ("fixed", "not_fixed"))))
        if name in notes and (txt := _notes_text(notes[name])):
            rows.append((name, num, "notes", *meta, title, txt))
    return rows, skipped


def build(db=DB, stats_dir=STATS):
    """Rebuild the index from scratch into db.tmp, then swap it in. -> {kind: count, 'skipped': n, 'ms': n}."""
    t0 = time.monotonic()
    db.parent.mkdir(parents=True, exist_ok=True)
    with open(db.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        rows, skipped = collect(stats_dir)
        tmp = db.with_suffix(".db.tmp")
        tmp.unlink(missing_ok=True)   # our own half-written temp from a crashed build, never data
        old = os.umask(0o077)         # file is born 600: it holds the private notes
        try:
            c = sqlite3.connect(tmp)
        finally:
            os.umask(old)
        try:
            c.executescript(SCHEMA)
            c.executemany("INSERT INTO docs (name, num, kind, status, pri, cat, env, closed, title, body) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
            c.execute("INSERT INTO docs_fts (rowid, title, body) SELECT id, title, body FROM docs")
            c.execute("INSERT INTO meta VALUES ('built', ?)", (time.strftime("%Y-%m-%d %H:%M:%S"),))
            c.commit()
        finally:
            c.close()
        os.chmod(tmp, 0o600)
        os.replace(tmp, db)
    counts = {k: sum(1 for r in rows if r[2] == k) for k in KINDS}
    return dict(counts, skipped=len(skipped), ms=int((time.monotonic() - t0) * 1000))


def fts_query(words):
    """User text -> a safe FTS5 query: every word quoted (AND of all), so no user text is FTS5 syntax. '' if none."""
    toks = re.findall(r"\w+", str(words or ""), flags=re.UNICODE)
    return " ".join(f'"{t}"' for t in toks[:20])


def _fresh(db, max_age):
    """True when db exists and was built less than max_age seconds ago."""
    try:
        return time.time() - db.stat().st_mtime < max_age
    except OSError:
        return False


def search(q, status=None, env=None, kinds=None, limit=20, db=DB, stats_dir=STATS, max_age=MAX_AGE):
    """Best matches first: [{name, num, kind, status, pri, cat, env, closed, title, snippet, score}].
    status / env filter by exact value / substring; kinds = a list of KINDS. Empty query -> []."""
    fq = fts_query(q)
    if not fq:
        return []
    if not _fresh(db, max_age):
        build(db, stats_dir)
    sql = ("SELECT d.name, d.num, d.kind, d.status, d.pri, d.cat, d.env, d.closed, d.title, "
           "snippet(docs_fts, 1, '[', ']', ' ... ', 16), bm25(docs_fts, 5.0, 1.0) AS s "
           "FROM docs_fts JOIN docs d ON d.id = docs_fts.rowid WHERE docs_fts MATCH ?")
    args = [fq]
    if status:
        sql += " AND d.status = ?"
        args.append(status)
    if env:
        sql += " AND d.env LIKE ?"
        args.append(f"%{env}%")
    if kinds:
        kinds = [k for k in kinds if k in KINDS]
        sql += f" AND d.kind IN ({','.join('?' * len(kinds))})"
        args += kinds
    sql += " ORDER BY s LIMIT ?"
    args.append(max(1, min(int(limit), 200)))
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        keys = ("name", "num", "kind", "status", "pri", "cat", "env", "closed", "title", "snippet", "score")
        # 12-08 first real run: snippets of notes held raw newlines (between "tool: ..." and "claude: ...") and broke the
        # one-hit-per-two-lines CLI output; flattened to spaces here so the MCP gets one-line snippets too.
        return [dict(zip(keys, r[:9] + (re.sub(r"\s+", " ", r[9] or ""),) + r[10:])) for r in c.execute(sql, args)]
    finally:
        c.close()


def stats(db=DB):
    """{'built': time, kind: count} of the current index, or {} when there is none."""
    if not db.exists():
        return {}
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        out = dict(c.execute("SELECT k, v FROM meta"))
        out.update(dict(c.execute("SELECT kind, count(*) FROM docs GROUP BY kind")))
        return out
    finally:
        c.close()


def main(argv):
    """CLI entry: build | search | stats (see module doc)."""
    ap = argparse.ArgumentParser(prog="ticket_index.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("stats")
    sp = sub.add_parser("search")
    sp.add_argument("words", nargs="+")
    sp.add_argument("--status")
    sp.add_argument("--env")
    sp.add_argument("--kind", action="append", choices=KINDS)
    sp.add_argument("-n", type=int, default=20)
    sp.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    if o.cmd == "build":
        r = build()
        print(" ".join(f"{k}={v}" for k, v in r.items()))
    elif o.cmd == "stats":
        print(json.dumps(stats()))
    else:
        hits = search(" ".join(o.words), status=o.status, env=o.env, kinds=o.kind, limit=o.n)
        if o.json:
            print(json.dumps(hits, ensure_ascii=False))
        for h in ([] if o.json else hits):
            print(f"{h['num'] or '-':>5} {h['kind']:<8} {h['status']:<11} {h['name']}\n      {h['snippet']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
