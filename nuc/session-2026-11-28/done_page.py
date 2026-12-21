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
import subprocess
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


def entries(tz: ZoneInfo) -> dict:
    """Everything done, newest first, plus the counts."""
    seen, rows = set(), []
    for it in _items(ALL, "TODO-ALL.md") + _items(DONE, "TODO-DONE.md"):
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
    <a href="/todo/">Back to To Do</a>
  </div>
</header>
<main id="list"><p>Loading…</p></main>
<script>
var data=null;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function draw(){
  var q=document.getElementById("q").value.toLowerCase().trim(),k=document.getElementById("k").value;
  var main=document.getElementById("list");main.textContent="";var day=null,ul=null,n=0;
  data.rows.forEach(function(r){
    if(k&&r.kind!==k)return;
    var hay=(r.id+" "+r.title+" "+(r.where||"")+" "+r.tags.join(" ")).toLowerCase();
    if(q&&hay.indexOf(q)<0)return;
    if(r.date!==day){day=r.date;main.appendChild(el("h2",null,day||"No date"));ul=el("ul");main.appendChild(ul)}
    var li=el("li");if(r.id)li.appendChild(el("span","id",r.id));
    r.tags.slice(0,3).forEach(function(t){li.appendChild(el("span","chip",t))});
    li.appendChild(document.createTextNode(r.title));
    if(r.where)li.appendChild(el("div","where",r.where));
    ul.appendChild(li);n++});
  if(!n)main.appendChild(el("p",null,"Nothing matches."));
}
fetch("/todo/api/done").then(function(r){return r.json()}).then(function(d){data=d;
  var t=document.getElementById("tally");
  [["Today",d.today],["Last 7 days",d.week],["All time",d.all],["To-do items",d.items],["Other work",d.tasks]].forEach(function(p){
    var b=el("div");b.appendChild(el("b",null,String(p[1])));b.appendChild(el("span",null,p[0]));t.appendChild(b)});
  draw()}).catch(function(){document.getElementById("list").textContent="Could not load the list."});
document.getElementById("q").addEventListener("input",draw);document.getElementById("k").addEventListener("change",draw);
</script></body></html>"""


def handle_get(path: str, tz: ZoneInfo):
    """For todo_api.py's do_GET: (code, body, content type) for /done and /api/done, else None."""
    if path in ("/done", "/done/"):
        return 200, PAGE, "text/html"
    if path == "/api/done":
        return 200, json.dumps(entries(tz)), "application/json"
    return None


if __name__ == "__main__":
    d = entries(ZoneInfo("America/New_York"))
    print({k: v for k, v in d.items() if k != "rows"})
    for r in d["rows"][:5]:
        print(html.escape(f"{r['date']} {r['id']} {r['title'][:70]}"))
