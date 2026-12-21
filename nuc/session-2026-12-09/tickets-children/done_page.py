#!/usr/bin/env python3
"""done_page.py - the /done page (T1068): one running tally of everything finished, newest first.

Jason 2026-11-28: "Make a /done that keeps track of done todo items and task too so we know what is done too
... make it simpler to /todo so we have a running tally". Served by todo_api.py (same sign-in, same port 8788):
    GET /done        the page          (Caddy: /done -> /todo/done, Jason only, like /todo)
    GET /api/done    the entries as JSON

Three sources, read fresh on every request (nothing cached, nothing written by this module):
    1. ticked items still in ~/nuc-homelab/TODO-ALL.md  ("- [x] **T0123**"; date = Done: line, else the newest
       "Review: (YYYY-MM-DD" on the item)
    2. closed items moved to ~/nuc-homelab/TODO-DONE.md (date = Done: line, else the "## YYYY-MM-DD" heading)
    3. work that never had a T-number:
       - ~/nuc-homelab/DONE-LOG.md, one line each:  "- 2026-11-28 | what was done | where"  (append-only;
         sessions add a line at the end of their work)
       - commits in the nuc-homelab git repo whose subject names no T-number (the T-numbered ones are already
         counted through 1. and 2.)
Counts: today, last 7 days, all time, in Jason's time zone (TODO_TZ, default America/New_York).
OUTCOME 2026-11-28: live behind /todo (Caddy /done -> /todo/done 302). First count: 261 (155 items, 106 other work); no-auth request 403; phone width 390 px: no sideways scroll.
"""
import datetime as dt
import html
import json
import re
import os
import sqlite3
import subprocess
from urllib.parse import parse_qs
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home() / "nuc-homelab"
ALL, DONE, LOG = HOME / "TODO-ALL.md", HOME / "TODO-DONE.md", HOME / "DONE-LOG.md"
ITEM = re.compile(r"^- \[x\] \*\*(T\d{4,})\*\*\s*((?:\[[^\]]+\])*)\s*(.*)$")
DATE = re.compile(r"(20\d\d-\d\d-\d\d)")


def _items(path: Path, source: str) -> list:
    """Ticked items in one list file: id, title, tags, date (YYYY-MM-DD or '')."""
    if not path.exists():
        return []
    out, cur, heading = [], None, ""
    for line in path.read_text(encoding="utf-8").split("\n"):
        h = re.match(r"^## (20\d\d-\d\d-\d\d)", line)
        if h:
            heading = h.group(1)
        m = ITEM.match(line)
        if m:
            cur = {"kind": "item", "id": m.group(1), "tags": re.findall(r"\[([^\]]+)\]", m.group(2)),
                   "title": m.group(3).strip(), "date": heading, "done_line": "", "review": "", "src": source}
            out.append(cur)
            continue
        if line.startswith("- ") or line.startswith("#"):
            cur = None
            continue
        if cur is not None:
            s = line.strip()
            if s.startswith("Done:"):
                d = DATE.search(s)
                cur["done_line"] = d.group(1) if d else cur["done_line"]
            elif s.startswith("Review:"):
                d = DATE.search(s[:40])
                if d and d.group(1) > cur["review"]:
                    cur["review"] = d.group(1)
    for it in out:
        it["date"] = it.pop("done_line") or it.pop("review", "") or it["date"]
        it.pop("review", None)
        it.pop("done_line", None)
    return out


def _log() -> list:
    """Off-list work from DONE-LOG.md: '- YYYY-MM-DD | what | where'."""
    if not LOG.exists():
        return []
    out = []
    for line in LOG.read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^- (20\d\d-\d\d-\d\d)\s*\|\s*([^|]+?)\s*(?:\|\s*(.+))?$", line)
        if m:
            out.append({"kind": "task", "id": "", "tags": [], "title": m.group(2), "where": m.group(3) or "",
                        "date": m.group(1), "src": "DONE-LOG.md"})
    return out


def _commits(tz: ZoneInfo, limit: int = 400) -> list:
    """nuc-homelab commits that name no T-number (those are counted as items already)."""
    try:
        r = subprocess.run(["git", "-C", str(HOME), "log", f"-{limit}", "--format=%ct%x09%s"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    for line in r.stdout.splitlines():
        ts, _, subj = line.partition("\t")
        if not ts.isdigit() or re.search(r"\bT\d{4,}\b", subj) or subj.lower().startswith(("todo", "merge")):
            continue
        day = dt.datetime.fromtimestamp(int(ts), tz).date().isoformat()
        out.append({"kind": "task", "id": "", "tags": ["commit"], "title": subj, "where": "nuc-homelab",
                    "date": day, "src": "git"})
    return out


def _tickets() -> list:
    """2026-12-01 ticket system: every Verified ticket in ~/nuc-homelab/tickets/closed/ (date = its Closed: line)."""
    out = []
    for p in sorted((HOME / "tickets" / "closed").glob("P*.md")):
        text = p.read_text(encoding="utf-8")
        title = re.search(r"^- \*\*Title:\*\* (.*)$", text, re.M)
        closed = re.findall(r"^- Closed: \((20\d\d-\d\d-\d\d)", text, re.M)
        out.append({"kind": "item", "id": p.stem, "tags": [p.stem[:2], p.stem.split("-")[1]],
                    "title": title.group(1) if title else p.stem, "date": closed[-1] if closed else "",
                    "src": "tickets/closed"})
    return out


def entries(tz: ZoneInfo) -> dict:
    """Everything done, newest first, plus the counts."""
    seen, rows = set(), []
    for it in _tickets() + _items(ALL, "TODO-ALL.md") + _items(DONE, "TODO-DONE.md"):
        if it["id"] in seen:          # an item can sit in both files during a move; count it once
            continue
        seen.add(it["id"])
        rows.append(it)
    rows += _log() + _commits(tz)
    rows.sort(key=lambda r: (r["date"] or "0000", r["id"]), reverse=True)
    today = dt.datetime.now(tz).date()
    week = (today - dt.timedelta(days=6)).isoformat()
    t = today.isoformat()
    return {"today": sum(r["date"] == t for r in rows), "week": sum(r["date"] >= week for r in rows),
            "all": len(rows), "items": sum(r["kind"] == "item" for r in rows),
            "tasks": sum(r["kind"] == "task" for r in rows), "rows": rows}



# ---------- 2026-12-09 (P2-UI-tickets-children-lean K2): the Done list reads a table, a page at a time ----------
# Jason: "the data in the page can be looked at if it's in a database". Before: every visit re-read 5 sources
# (~92 ms) and sent all ~1,000 rows (160 KB JSON), and the page drew 2,622 elements. Now: table `done` in
# tickets.db (tickets.py db only drops `tickets`), rebuilt from entries() when the sources' fingerprint changes
# (Jason chose "rebuild on visit when changed"), and /api/done returns 50 rows per call. Any database error falls
# back to the old full read, so the page never goes blank.
DB = Path(os.environ.get("DONE_DB", str(HOME / "tickets.db")))
SCHEMA = """CREATE TABLE IF NOT EXISTS done (n INTEGER PRIMARY KEY, kind TEXT, id TEXT, tags TEXT, title TEXT,
  where_ TEXT, date TEXT, src TEXT, hay TEXT);
CREATE INDEX IF NOT EXISTS done_date ON done(date);
CREATE TABLE IF NOT EXISTS done_meta (k TEXT PRIMARY KEY, v TEXT);"""
PAGE_ROWS, MAX_ROWS = 50, 200


def _stamp() -> str:
    """Fingerprint of every source: size + mtime of the 3 lists, each closed ticket, and the git HEAD log."""
    parts = []
    for p in [ALL, DONE, LOG, HOME / ".git" / "logs" / "HEAD"] + sorted((HOME / "tickets" / "closed").glob("P*.md")):
        try:
            st = p.stat()
            parts.append(f"{p.name}:{st.st_size}:{st.st_mtime_ns}")
        except OSError:
            parts.append(f"{p.name}:-")
    return "|".join(parts)


def _sync(con, tz: ZoneInfo) -> None:
    """Rebuild the table when a source changed (one transaction, so a reader never sees it half full)."""
    con.executescript(SCHEMA)
    stamp = _stamp()
    old = con.execute("SELECT v FROM done_meta WHERE k = 'stamp'").fetchone()
    if old and old[0] == stamp:
        return
    rows = entries(tz)["rows"]
    with con:
        con.execute("DELETE FROM done")
        con.executemany("INSERT INTO done VALUES (?,?,?,?,?,?,?,?,?)", [
            (i, r["kind"], r["id"], json.dumps(r["tags"]), r["title"], r.get("where", ""), r["date"], r["src"],
             f"{r['id']} {r['title']} {r.get('where', '')} {' '.join(r['tags'])}".lower()) for i, r in enumerate(rows)])
        con.execute("INSERT OR REPLACE INTO done_meta VALUES ('stamp', ?)", (stamp,))


def sync_db(path=None, tz: ZoneInfo = None) -> int:
    """For `tickets.py db`: refresh the done table in tickets.db (or PATH) now; returns its row count."""
    con = sqlite3.connect(Path(path) if path else DB, timeout=5)
    try:
        _sync(con, tz or ZoneInfo(os.environ.get("TODO_TZ", "America/New_York")))
        return con.execute("SELECT COUNT(*) FROM done").fetchone()[0]
    finally:
        con.close()


def _args(qs: str) -> tuple:
    """offset, limit, search text, kind, random order; bad values fall back to the defaults (never an error)."""
    a = {k: v[0] for k, v in parse_qs(qs or "").items()}
    num = lambda k, d, hi: min(hi, int(a[k])) if a.get(k, "").isdigit() else d
    kind = a.get("k", "") if a.get("k", "") in ("item", "task") else ""
    return (num("offset", 0, 10 ** 6), max(1, num("limit", PAGE_ROWS, MAX_ROWS)), a.get("q", "")[:100].lower().strip(), kind,
            a.get("order") == "random")


def page_of(tz: ZoneInfo, qs: str = "") -> dict:
    """Counts + one page of rows (newest first) matching q/k. Falls back to the file read if SQLite fails."""
    off, lim, q, kind, rnd = _args(qs)   # rnd: Jason 12-09 "maybe show random tickets" (a fresh random pick each call)
    today = dt.datetime.now(tz).date()
    t, week = today.isoformat(), (today - dt.timedelta(days=6)).isoformat()
    try:
        con = sqlite3.connect(DB, timeout=5)
        try:
            _sync(con, tz)
            c = con.execute("SELECT SUM(date = ?), SUM(date >= ?), COUNT(*), SUM(kind = 'item'), SUM(kind = 'task') "
                            "FROM done", (t, week)).fetchone()
            where, args = [], []
            if kind:
                where.append("kind = ?"); args.append(kind)
            if q:
                where.append("instr(hay, ?) > 0"); args.append(q)
            w = (" WHERE " + " AND ".join(where)) if where else ""
            match = con.execute("SELECT COUNT(*) FROM done" + w, args).fetchone()[0]
            rows = [{"kind": k, "id": i, "tags": json.loads(tg), "title": ti, "where": wh, "date": d, "src": s}
                    for k, i, tg, ti, wh, d, s in con.execute(
                        "SELECT kind, id, tags, title, where_, date, src FROM done" + w + (" ORDER BY random() LIMIT ?" if rnd else " ORDER BY n LIMIT ? OFFSET ?"),
                        args + ([lim] if rnd else [lim, off]))]
        finally:
            con.close()
        counts = [x or 0 for x in c]
    except sqlite3.Error:
        e = entries(tz)
        hit = [r for r in e["rows"] if (not kind or r["kind"] == kind) and (not q or q in
               f"{r['id']} {r['title']} {r.get('where', '')} {' '.join(r['tags'])}".lower())]
        if rnd:
            import random
            hit = random.sample(hit, min(lim, len(hit)))
        counts, match, rows = [e["today"], e["week"], e["all"], e["items"], e["tasks"]], len(hit), (hit if rnd else hit[off:off + lim])
    return dict(zip(("today", "week", "all", "items", "tasks"), counts), match=match, offset=off, random=rnd, rows=rows)


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Done</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d2327;--muted:#5a666e;--line:#d9d6cc;--accent:#2a6786;--good:#2f6b2f;--chip:#ebe8df}
@media (prefers-color-scheme:dark){:root{--bg:#14181b;--card:#1d2327;--ink:#e8e6e1;--muted:#a3adb4;--line:#353e44;
  --accent:#7cc0de;--good:#9ad19a;--chip:#2a3238}}
*{box-sizing:border-box}html{color-scheme:light dark}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 16px;z-index:2}
h1{font-size:1.4rem;margin:0 0 4px}a{color:var(--accent)}
.tally{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0}
.tally div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:6px 12px;min-width:84px}
.tally b{display:block;font-size:1.4rem;font-variant-numeric:tabular-nums}.tally span{color:var(--muted);font-size:.85rem}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
input,select{font:inherit;padding:8px 10px;min-height:44px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}
input{flex:1;min-width:180px}
main{padding:8px 16px 40px;max-width:900px}
h2{font-size:1rem;margin:18px 0 6px;color:var(--muted)}
ul{list-style:none;margin:0;padding:0}
li{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px;margin:6px 0;overflow-wrap:anywhere}
.id{font-weight:600;color:var(--good);margin-right:6px}.chip{display:inline-block;background:var(--chip);border-radius:6px;
  padding:0 6px;font-size:.8rem;color:var(--muted);margin-right:4px}.where{color:var(--muted);font-size:.85rem}
</style></head><body>
<header>
  <h1>Done</h1>
  <div class="tally" id="tally" aria-live="polite"></div>
  <div class="row">
    <label for="q" style="position:absolute;left:-9999px">Search</label>
    <input id="q" type="search" autocomplete="off" placeholder="Search: a word or T-number">
    <label for="k" style="position:absolute;left:-9999px">Show</label>
    <select id="k"><option value="">Everything</option><option value="item">To-do items</option>
      <option value="task">Other work</option></select>
    <label for="o" style="position:absolute;left:-9999px">Order</label>
    <select id="o"><option value="">Newest first</option><option value="random">Random 50</option></select>
    <a href="/tickets/">Back to To Do</a>
  </div>
</header>
<main id="list"><p>Loading…</p></main>
<p style="padding:0 16px 40px"><button id="more" type="button" hidden style="font:inherit;min-height:44px;padding:8px 16px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)">Show more</button></p>
<script>
// 12-09 (P2-UI-tickets-children-lean K2): the server keeps the list in a table and sends 50 rows per call;
// search and the kind filter run there too. "Show more" asks for the next 50. A newer request wins over a slower older one.
var day=null,ul=null,shown=0,seq=0,tallied=false,timer=0;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function tally(d){var t=document.getElementById("tally");
  [["Today",d.today],["Last 7 days",d.week],["All time",d.all],["To-do items",d.items],["Other work",d.tasks]].forEach(function(p){
    var b=el("div");b.appendChild(el("b",null,String(p[1])));b.appendChild(el("span",null,p[0]));t.appendChild(b)});tallied=true}
function add(rows){var main=document.getElementById("list");
  rows.forEach(function(r){
    if(r.date!==day){day=r.date;main.appendChild(el("h2",null,day||"No date"));ul=el("ul");main.appendChild(ul)}
    var li=el("li");if(r.id)li.appendChild(el("span","id",r.id));
    r.tags.slice(0,3).forEach(function(t){li.appendChild(el("span","chip",t))});
    li.appendChild(document.createTextNode(r.title));
    if(r.where)li.appendChild(el("div","where",r.where));
    ul.appendChild(li)});shown+=rows.length}
function load(fresh){var my=++seq,more=document.getElementById("more");
  var q=document.getElementById("q").value.trim(),k=document.getElementById("k").value,o=document.getElementById("o").value;
  var u="/tickets/api/done?offset="+(fresh?0:shown)+"&q="+encodeURIComponent(q)+"&k="+encodeURIComponent(k)+"&order="+o;
  more.disabled=true;
  fetch(u).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){if(my!==seq)return;
    if(!tallied)tally(d);
    var main=document.getElementById("list");if(fresh){main.textContent="";day=null;ul=null;shown=0}
    add(d.rows);if(!shown)main.appendChild(el("p",null,"Nothing matches."));
    more.hidden=!d.random&&shown>=d.match;more.disabled=false;
    more.textContent=d.random?"Another random 50":"Show more ("+(d.match-shown)+" left)"})
  .catch(function(){if(my!==seq)return;more.disabled=false;document.getElementById("list").textContent="Could not load the list."})}
document.getElementById("q").addEventListener("input",function(){clearTimeout(timer);timer=setTimeout(function(){load(true)},250)});
document.getElementById("k").addEventListener("change",function(){load(true)});
document.getElementById("o").addEventListener("change",function(){load(true)});
document.getElementById("more").addEventListener("click",function(){load(document.getElementById("o").value==="random")});
load(true);
</script></body></html>"""


def handle_get(path: str, tz: ZoneInfo, qs: str = ""):
    """For todo_api.py's do_GET: (code, body, content type) for /done and /api/done (?offset&limit&q&k), else None."""
    if path in ("/done", "/done/"):
        return 200, PAGE, "text/html"
    if path == "/api/done":
        return 200, json.dumps(page_of(tz, qs)), "application/json"
    return None


if __name__ == "__main__":
    d = entries(ZoneInfo("America/New_York"))
    print({k: v for k, v in d.items() if k != "rows"})
    for r in d["rows"][:5]:
        print(html.escape(f"{r['date']} {r['id']} {r['title'][:70]}"))
