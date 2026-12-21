#!/usr/bin/env python3
"""case_page.py - /todo/t/<ID>: one ticket as an IT case view (ticket v2, part 4b, first slice).

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 4/6, sub-part 4b. Jason's asks (2026-12-06):
  (c) case view at /todo/t/<ID>, served by todo_api (no new Caddy route, no static page), tabs that flip smoothly:
      Overview / Steps 1..n / Notes / Docs / Sources / Pictures.
  (e) Sources tab lists every link the fix used.
  4b add-on: stopwatch from the start, items added after the start counted by kind (UI, Feature, Security, Design,
      Efficiency) plus problems hit, AI version on top and Jason's notes at the bottom.
  4c (Jason 12-06, live 12-07): NO commit list. WAS a "Commits" list from `git log --grep NAME` in the Docs tab;
      replaced by work_stats counters (time, tokens, cost, files, tool runs, +/- lines per language with a logo), the
      tool and script run counts in Docs, and the research links the ticket's sessions used added to Sources.
4b leftovers (2026-12-06 22:xx): the owner-only Technician notes editor and Pictures. WAS read-only (slice 1).
    POST /api/case/<ID>/note        {"text", "kind"}  -> tickets_lib.note(NAME, "(Jason) text", kind): one History
                                    line that JASON_RE files under Jason's notes; kind tags it as scope added
    POST /api/case/<ID>/pic         raw image body (png/jpeg/webp/gif, <= 8 MB, type from the magic bytes, NOT from
                                    the Content-Type header or a file name; SVG refused: it can carry script)
    POST /api/case/<ID>/pic-remove  {"file"}  -> moved to .removed/ (never deleted)
    GET  /api/case/<ID>/pic/<file>  the picture; <file> must match PIC_NAME, so no path ever reaches the disk
Pictures live in ~/ticket-stats/pics/<ID>/ (700, outside the git repo so images never bloat it). Owner-only because
todo_api's allowed() refuses everyone but Jason before any route runs; POSTs also need Sec-Fetch-Site same-origin.
Not built yet: the closed-ticket PDF (part 5, on the Pi), bold "what changed" from Jason's notes.

Served by todo_api.py on 127.0.0.1:8788 behind Caddy `handle_path /todo/*` (sign-in, Jason only). No new port.
    GET /t/<ID>          the page (ID = the ticket's permanent number, tickets/.next-id)
    GET /case.js         the page script (no inline script, so CSP script-src 'self')
    GET /api/case/<ID>   JSON for the page
Security: every ticket string reaches the page as JSON and is set with textContent, never innerHTML; links in the
Sources tab are only http(s) URLs found in the ticket text and open with rel=noopener noreferrer.
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402
import tickets_perf as tp  # noqa: E402
try:
    import work_stats as ws   # 4c counters; a broken module only hides them, the case view still loads
except Exception:  # noqa: BLE001
    ws = None

# Same strict CSP as progress_page (perf_meter flagged 'unsafe-inline' there on 12-06; this page never had it).
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

_IDS = {"key": None, "map": {}}
ID_LINE = re.compile(r"^- \*\*ID:\*\*\s*(\d+)\s*$", re.M)
URL_RE = re.compile(r"https?://[^\s)<>\"'`]+")
# Kinds for "items added after start" (Jason 12-06: UI, Feature, Security, Design, Efficiency; plus problems hit).
# Keyword match on History lines; a line can count for more than one kind. Rough on purpose: it is a tally, not a judge.
KINDS = {
    "UI": r"\b(ui|page|mobile|phone|button|tab|layout|rows?|badge)\b",
    "Feature": r"\b(add|new|more scope|feature|email|pdf|stopwatch)\b",
    "Security": r"\b(security|csp|auth|sign-in|secret|owner-only|xss|csrf)\b",
    "Design": r"\b(design|theme|color|colour|font|favicon|space glyph|polish)\b",
    "Efficiency": r"\b(perf|fast|cache|gzip|ms\b|heap|speed|efficien)",
}
# Jason's own words: "(2026-12-06 Jason)" or "(Jason)". WAS a bare 'Jason)' substring; the 12-06 browser check showed
# it also caught "...adding it needs Jason)" in an autopilot line, filing AI text under Jason's notes.
# 4b leftovers (12-06 22:10): tightened again. WAS "(Jason)" ANYWHERE in the line; the sandbox browser test showed an
# autopilot line ending "...needs a new token (Jason)." filed under Jason's notes. Now the marker must come right
# after the History stamp, the only place tickets.py / the notes editor put it: "Review: (2026-12-06 22:07) (Jason) ..."
# or the older "Review: (2026-12-06) (2026-12-06 Jason) ...".
JASON_RE = re.compile(r"^[^(]*\([\d\- :]+\) \((?:\d{4}-\d{2}-\d{2} )?Jason\)")
PICS = pathlib.Path.home() / "ticket-stats" / "pics"
PIC_MAX = 8 * 1024 * 1024          # one phone photo is 2-5 MB; Caddy's /todo route has no body limit of its own
PIC_PER_TICKET = 60
PIC_NAME = re.compile(r"[0-9a-f]{16}\.(png|jpg|gif|webp)")
PIC_TYPE = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
NOTE_MAX = 600                     # Jason 12-06: notes are 1-2 sentences, maybe a link
PROBLEM_RE = re.compile(r"\b(error|fail(ed|s)?|broke|crash|bug|wrong|blocked|refused)\b", re.I)


def _key():
    """Changes when any open or closed ticket file changes (count + newest mtime)."""
    files = list(tl.ROOT.glob("P*.md")) + list(tl.CLOSED.glob("P*.md"))
    return (len(files), max((f.stat().st_mtime_ns for f in files), default=0))


def name_for(tid):
    """Ticket name for a permanent ID, or None. Map rebuilt only when a ticket file changed."""
    k = _key()
    if _IDS["key"] != k:
        m = {}
        for f in list(tl.ROOT.glob("P*.md")) + list(tl.CLOSED.glob("P*.md")):
            hit = ID_LINE.search(f.read_text(encoding="utf-8"))
            if hit and tl.NAME_RE.match(f.stem):
                m[int(hit.group(1))] = f.stem
        _IDS["map"], _IDS["key"] = m, k
    return _IDS["map"].get(tid)


def commits(name, tid):
    """Commits in ~/nuc-homelab whose message holds the exact ticket name or '#<ID>'. Loose words like 'v2' are NOT
    guessed, so the list never shows an unrelated commit (it can miss commits whose message omits both)."""
    try:
        out = subprocess.run(["git", "-C", str(tl.REPO), "log", "--format=%h%x09%ad%x09%s", "--date=short",
                              "-F", "--grep", name, "--grep", f"#{tid}", "-n", "60"],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = []
    for line in out.splitlines():
        h, d, s = (line.split("\t", 2) + ["", ""])[:3]
        rows.append({"hash": h, "date": d, "subject": s})
    return rows


def _split_history(t, start):
    """History -> (ai_lines, jason_lines, scope_counts, problems). Jason's own words carry '(Jason)' in the line."""
    ai, jason = [], []
    counts = {k: 0 for k in KINDS}
    problems = 0
    for h in t["history"]:
        d = tv._DATE.search(h)
        date = d.group(1) if d else ""
        row = {"date": date, "kind": h.split(":", 1)[0], "text": h}
        (jason if JASON_RE.search(h) else ai).append(row)
        if start and date and date >= start:
            low = h.lower()
            if JASON_RE.search(h):   # scope added by Jason after work started
                for k, rx in KINDS.items():
                    if re.search(rx, low):
                        counts[k] += 1
            if PROBLEM_RE.search(h):
                problems += 1
    return ai, jason, counts, problems


def pic_kind(b):
    """Image type from the first bytes, or None. The browser's Content-Type and the file name are never trusted."""
    if b.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if b.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    return None


def pics(tid):
    """Pictures of one ticket, oldest first: [{"file", "kb"}]."""
    d = PICS / str(tid)
    if not d.is_dir():
        return []
    fs = sorted((f for f in d.iterdir() if f.is_file() and PIC_NAME.fullmatch(f.name)), key=lambda f: f.stat().st_mtime)
    return [{"file": f.name, "kb": round(f.stat().st_size / 1024)} for f in fs]


def save_pic(tid, data):
    """(code, json) after storing one upload. Name = first 16 hex of its sha256, so a repeat upload is a no-op."""
    name = name_for(tid)
    if not name:
        return 404, '{"error":"no ticket with that number"}'
    kind = pic_kind(data)
    if not kind:
        return 415, '{"error":"only png, jpeg, webp or gif pictures"}'
    d = PICS / str(tid)
    fn = hashlib.sha256(data).hexdigest()[:16] + "." + kind
    if (d / fn).exists():
        return 200, json.dumps({"ok": True, "file": fn, "dup": True})
    if len(pics(tid)) >= PIC_PER_TICKET:
        return 409, '{"error":"this ticket already has the most pictures allowed (60)"}'
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = d / (".up-" + fn)
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o600)
    os.replace(tmp, d / fn)
    # Logged as an event (AI log), NOT as a Jason note: the 12-06 sandbox run showed add/remove lines burying his notes.
    tl.note(name, f"Picture added: {fn} ({round(len(data) / 1024)} KB)")
    return 200, json.dumps({"ok": True, "file": fn})


def remove_pic(tid, fn):
    """Move one picture to .removed/ (kept, never deleted)."""
    name = name_for(tid)
    if not name or not isinstance(fn, str) or not PIC_NAME.fullmatch(fn) or not (PICS / str(tid) / fn).is_file():
        return 404, '{"error":"no such picture"}'
    trash = PICS / str(tid) / ".removed"
    trash.mkdir(exist_ok=True, mode=0o700)
    os.replace(PICS / str(tid) / fn, trash / fn)
    tl.note(name, f"Picture removed: {fn}")
    return 200, '{"ok":true}'


def add_note(tid, text, kind):
    """One Jason note as a History line. kind '' or one of tickets_lib.NOTE_KINDS."""
    name = name_for(tid)
    if not name:
        return 404, '{"error":"no ticket with that number"}'
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    kind = str(kind or "")
    if not text:
        return 400, '{"error":"empty note"}'
    if len(text) > NOTE_MAX:
        return 400, json.dumps({"error": f"keep it under {NOTE_MAX} characters"})
    if kind and kind not in tl.NOTE_KINDS:
        return 400, '{"error":"bad kind"}'
    tl.note(name, "(Jason) " + text, kind)
    return 200, '{"ok":true}'


def handle_post(path, body):
    """JSON POSTs (todo_api has already checked owner, same-origin and parsed the JSON body). None = not ours."""
    m = re.fullmatch(r"/api/case/(\d{1,6})/(note|pic-remove)", path)
    if not m:
        return None
    tid = int(m.group(1))
    if m.group(2) == "note":
        return add_note(tid, body.get("text"), body.get("kind"))
    return remove_pic(tid, body.get("file"))


def handle_upload(path, length, rfile):
    """Raw-body picture upload. None = not ours. length = the Content-Length header (already an int)."""
    m = re.fullmatch(r"/api/case/(\d{1,6})/pic", path)
    if not m:
        return None
    if length <= 0:
        return 400, '{"error":"empty upload"}'
    if length > PIC_MAX:
        return 413, '{"error":"picture over 8 MB"}'
    return save_pic(int(m.group(1)), rfile.read(length))


def case(tid):
    """JSON-ready dict for one ticket, or None."""
    name = name_for(tid)
    if not name:
        return None
    t = tl.read(name)
    f = t["fields"]
    start = tv.started_on(t)
    ai, jason, counts, problems = _split_history(t, start)
    code = tl.REPO / "todo-code" / f"{name}.md"
    urls = sorted(set(u.rstrip(".,;") for u in URL_RE.findall(t["text"])))
    used = [u for u in (ws.links_for(name) if ws else []) if u not in urls]
    return {
        "id": tid, "name": name, "closed": t["closed"], "title": f.get("Title", ""),
        "fields": {k: f.get(k, "") for k in ("Status", "Priority / Category", "Address", "Area",
                                              "Effort / Need / Difficulty", "Target Device / Env", "Affected Files",
                                              "Issue", "Reproduction Steps", "Acceptance Criteria", "Plan",
                                              "Verification Gate")},
        "badges": {"sec": tv.sec_score(t), "pri": tv.pri_score(t)},
        "speed": tp.perf(t),   # 2026-12-07: Lighthouse (Chrome) scores of this ticket's page, or None
        "tags": tv.tags(t), "progress": tv.progress(t),
        "parts": tv.parts(t), "questions": t["questions"],
        "started": start, "created": next((h[9:].strip() for h in t["history"] if h.startswith("Created:")), ""),
        "scope": counts, "problems": problems,
        "ai": ai, "jason": jason,
        "work": ws.for_ticket(name) if ws else None, "work_asof": ws.asof() if ws else "",
        "docs": {"code_file": f"todo-code/{name}.md" if code.exists() else "",
                 "affected": f.get("Affected Files", "")},
        "affects": tw.affects_of(name) if tw else None, "related": tw.related(t) if tw else [],
        "prompt": tl.prompt(name),
        "sources": urls, "sources_used": used, "pics": pics(tid), "note_kinds": list(tl.NOTE_KINDS), "note_max": NOTE_MAX,
    }


try:   # 2026-12-07 memo + spider web (Jason: a human version of the ticket, linked to the others)
    import ticket_web as tw
    import memo_js
except Exception:  # noqa: BLE001  the case page still works without them
    tw = memo_js = None


def handle_get(path):
    """(code, body, ctype) for our paths, else None (todo_api falls through)."""
    m = re.fullmatch(r"/t/(\d{1,6})/?", path)
    if m:
        return 200, PAGE, "text/html"
    if path == "/case.js":
        return 200, JS, "text/javascript"
    if path == "/memo.js" and memo_js:
        return 200, memo_js.JS, "text/javascript"
    if path == "/memo.css" and memo_js:
        return 200, memo_js.CSS, "text/css"
    m = re.fullmatch(r"/api/case/(\d{1,6})/pic/([0-9a-f]{16}\.(?:png|jpg|gif|webp))", path)
    if m:
        f = PICS / m.group(1) / m.group(2)
        if not f.is_file():
            return 404, '{"error":"no such picture"}', "application/json"
        return 200, f.read_bytes(), PIC_TYPE[m.group(2).rsplit(".", 1)[1]]
    m = re.fullmatch(r"/api/case/(\d{1,6})", path)
    if m:
        c = case(int(m.group(1)))
        if c is None:
            return 404, '{"error":"no ticket with that number"}', "application/json"
        return 200, json.dumps(c, ensure_ascii=False), "application/json"
    return None


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Case</title>
<link rel="stylesheet" href="/tickets/memo.css">
<style>
:root{--bg:#f6f5fb;--card:#fff;--ink:#1b1830;--dim:#5b5670;--accent:#5b3fd6;--on:#fff;--line:#e2dff0;--soft:#efeafd;
--red:#b71c1c;--green:#1b5e20}
@media (prefers-color-scheme:dark){:root{--bg:#0b0a12;--card:#16141f;--ink:#ece9f5;--dim:#a9a3bd;--accent:#9b7bff;
--on:#0b0a12;--line:#2b2740;--soft:#221d36;--red:#ef5350;--green:#4caf50}}
*{box-sizing:border-box}
body{margin:0;-webkit-font-smoothing:antialiased;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:960px;margin:0 auto;padding:16px 14px 48px}
a{color:var(--accent)}
.top{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:baseline;color:var(--dim);font-size:.85rem}
h1{font-size:1.25rem;margin:6px 0 4px;text-wrap:balance;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 12px}
.chip{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:2px 10px;font-size:.82rem;font-variant-numeric:tabular-nums}
.chip b{font-weight:650}
.watch{font-variant-numeric:tabular-nums}
[role=tablist]{display:flex;gap:4px;overflow-x:auto;border-bottom:1px solid var(--line);margin:8px 0 0;scrollbar-width:thin}
[role=tab]{all:unset;cursor:pointer;padding:10px 12px;min-height:24px;border-bottom:2px solid transparent;color:var(--dim);white-space:nowrap}
[role=tab][aria-selected=true]{color:var(--ink);border-color:var(--accent);font-weight:600}
[role=tab]:focus-visible,:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
[role=tabpanel]{background:var(--card);border:1px solid var(--line);border-top:0;border-radius:0 0 12px 12px;padding:14px;
animation:in .16s ease-out}
@keyframes in{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){[role=tabpanel]{animation:none}}
dl{display:grid;grid-template-columns:minmax(7rem,12rem) 1fr;gap:6px 14px;margin:0}
dt{color:var(--dim);font-size:.85rem}dd{margin:0;overflow-wrap:anywhere;white-space:pre-wrap}
@media (max-width:560px){dl{grid-template-columns:1fr}dt{margin-top:6px}}
ol.steps{list-style:none;padding:0;margin:0}
ol.steps li{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}
.mk{flex:none;width:1.6rem;height:1.6rem;border-radius:50%;display:grid;place-items:center;font-size:.8rem;font-weight:700;
background:var(--soft);color:var(--ink)}
.mk.x{background:var(--green);color:#fff}.mk.err{background:var(--red);color:#fff}
.small{color:var(--dim);font-size:.82rem}
.log{list-style:none;padding:0;margin:0}.log li{padding:7px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
h2{font-size:1rem;margin:18px 0 6px}h2:first-child{margin-top:0}
.empty{color:var(--dim);font-style:italic}
form.note{display:grid;gap:8px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
textarea,select,button.btn{font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px}
textarea{min-height:5rem;resize:vertical;width:100%}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
button.btn{cursor:pointer;min-height:36px;padding:6px 14px;background:var(--accent);color:var(--on);border-color:var(--accent);font-weight:600}
button.btn.ghost{background:transparent;color:var(--ink);border-color:var(--line);font-weight:500}
button.btn:active{transform:scale(.96)}button.btn:disabled{opacity:.6;cursor:progress}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin:0 0 12px}
figure{margin:0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--bg)}
figure img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;outline:1px solid rgba(0,0,0,.08);outline-offset:-1px}
figcaption{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:4px 6px;font-size:.78rem;color:var(--dim)}
figcaption button{all:unset;cursor:pointer;color:var(--red);padding:4px;min-height:24px}
figcaption button:focus-visible{outline:2px solid var(--accent)}
</style></head>
<body><main>
<div class="top"><a href="/tickets/progress">&larr; All tickets</a><span id="no"></span></div>
<h1 id="title">Loading&hellip;</h1>
<div class="meta" id="meta"></div>
<div role="tablist" aria-label="Case sections" id="tabs"></div>
<div id="panels"></div>
<p class="small" id="err" role="status"></p>
</main><script src="/tickets/work.js"></script><script src="/tickets/memo.js"></script><script src="/tickets/case.js"></script></body></html>
"""

JS = r"""
"use strict";
const $=id=>document.getElementById(id);
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function chip(label,val){const c=el("span","chip");c.append(label+" ",el("b",null,String(val)));return c}
function empty(t){return el("p","empty",t)}
const TABS=["Overview","Steps","Notes","Docs","Sources","Pictures"];
function tabs(panels){
  const tl=$("tabs"),pw=$("panels");
  TABS.forEach((name,i)=>{
    const b=el("button",null,name);b.setAttribute("role","tab");b.id="tab-"+i;b.setAttribute("aria-controls","p-"+i);
    const p=panels[i];p.setAttribute("role","tabpanel");p.id="p-"+i;p.setAttribute("aria-labelledby",b.id);p.tabIndex=0;
    b.onclick=()=>pick(i,true);tl.append(b);pw.append(p)});
  tl.addEventListener("keydown",e=>{const n=TABS.length,cur=+document.activeElement.id.split("-")[1];
    let j=null;if(e.key==="ArrowRight")j=(cur+1)%n;else if(e.key==="ArrowLeft")j=(cur+n-1)%n;else if(e.key==="Home")j=0;else if(e.key==="End")j=n-1;
    if(j!=null){e.preventDefault();pick(j,true);$("tab-"+j).focus()}});
  const h=location.hash.slice(1).toLowerCase(),start=Math.max(0,TABS.findIndex(t=>t.toLowerCase()===h));pick(start,false);
}
function pick(i,push){TABS.forEach((_,j)=>{const b=$("tab-"+j),on=i===j;b.setAttribute("aria-selected",on);b.tabIndex=on?0:-1;$("p-"+j).hidden=!on});
  if(push)history.replaceState(null,"","#"+TABS[i].toLowerCase())}
function dl(pairs){const d=el("dl");pairs.forEach(([k,v])=>{if(!v)return;d.append(el("dt",null,k),el("dd",null,v))});return d}
function logList(rows){const u=el("ul","log");rows.forEach(r=>u.append(el("li",null,r.text)));return u}
function stopwatch(start,closed){
  if(!start)return null;const s=chip("Clock","");const b=s.querySelector("b");b.className="watch";
  const t0=new Date(start+"T00:00:00");
  function tick(){let m=Math.max(0,Math.floor((Date.now()-t0)/60000));const d=Math.floor(m/1440);m-=d*1440;
    b.textContent=(d?d+"d ":"")+Math.floor(m/60)+"h "+String(m%60).padStart(2,"0")+"m"+(closed?" (closed)":"")}
  tick();if(!closed)setInterval(tick,30000);s.title="Since work started "+start+" (day precision: History lines carry dates only)";return s}
async function post(url,body,type){const r=await fetch(url,{method:"POST",headers:{"Content-Type":type||"application/json"},
  body:type?body:JSON.stringify(body)});let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j}
function reloadTo(tab){location.hash=tab;location.reload()}
// Technician notes (4b, owner-only: todo_api refuses anyone but Jason). Saved as one History line "(Jason) text".
function noteForm(c){const f=el("form","note");f.noValidate=true;
  const lab=el("label",null,"Add a technician note (1\u20132 sentences; a link is fine)");lab.htmlFor="nt-text";
  const ta=el("textarea");ta.id="nt-text";ta.maxLength=c.note_max;ta.required=true;
  const kl=el("label",null,"Counts as");kl.htmlFor="nt-kind";const ks=el("select");ks.id="nt-kind";
  ks.append(new Option("just a note",""));c.note_kinds.forEach(k=>ks.append(new Option(k==="problem"?"problem hit":"scope added: "+k,k)));
  const b=el("button","btn","Save note");b.type="submit";const st=el("span","small");st.setAttribute("role","status");
  const left=el("span","small");const upd=()=>left.textContent=(c.note_max-ta.value.length)+" left";ta.oninput=upd;upd();
  const r1=el("div","row");r1.append(kl,ks);const r2=el("div","row");r2.append(b,left,st);f.append(lab,ta,r1,r2);
  f.onsubmit=async e=>{e.preventDefault();if(!ta.value.trim()){st.textContent="Write something first.";ta.focus();return}
    b.disabled=true;st.textContent="Saving\u2026";
    try{await post("/tickets/api/case/"+c.id+"/note",{text:ta.value,kind:ks.value});reloadTo("notes")}
    catch(er){st.textContent="Not saved: "+er.message;b.disabled=false}};
  return f}
// Pictures (4b). The server checks the type from the file's first bytes; accept= only filters the picker.
function picsTab(c){const w=el("div");
  if(c.pics.length){const g=el("div","grid");c.pics.forEach((p,i)=>{const fg=el("figure");const a=el("a");
      a.href="/tickets/api/case/"+c.id+"/pic/"+p.file;a.target="_blank";a.rel="noopener";const im=el("img");im.src=a.href;
      im.alt="Picture "+(i+1)+" for ticket #"+c.id;im.loading="lazy";a.append(im);
      const cap=el("figcaption");const rm=el("button",null,"Remove");rm.type="button";rm.setAttribute("aria-label","Remove picture "+(i+1));
      rm.onclick=async()=>{if(rm.dataset.sure!=="1"){rm.dataset.sure="1";rm.textContent="Sure? Remove";return}
        rm.textContent="Removing\u2026";try{await post("/tickets/api/case/"+c.id+"/pic-remove",{file:p.file});reloadTo("pictures")}
        catch(er){rm.textContent="Failed: "+er.message}};
      cap.append(el("span",null,"#"+(i+1)+" \u00B7 "+p.kb+" KB"),rm);fg.append(a,cap);g.append(fg)});w.append(g)}
  else w.append(empty("No pictures yet."));
  const lab=el("label","btn ghost","Add pictures");const inp=el("input");inp.type="file";inp.multiple=true;
  inp.accept="image/png,image/jpeg,image/webp,image/gif";inp.id="pic-in";lab.htmlFor="pic-in";
  inp.style.cssText="position:absolute;width:1px;height:1px;opacity:0";const st=el("span","small");st.setAttribute("role","status");
  inp.onchange=async()=>{const fs=[...inp.files];let n=0;for(const f of fs){st.textContent="Uploading "+(++n)+" of "+fs.length+"\u2026";
      if(f.size>8*1024*1024){st.textContent=f.name+" is over 8 MB.";return}
      try{await post("/tickets/api/case/"+c.id+"/pic",f,f.type||"application/octet-stream")}catch(er){st.textContent=f.name+": "+er.message;return}}
    reloadTo("pictures")};
  const r=el("div","row");lab.style.cssText="display:inline-flex;align-items:center;cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:6px 14px;min-height:36px";
  r.append(lab,inp,el("span","small","PNG, JPEG, WebP or GIF, up to 8 MB each."),st);w.append(r);return w}
async function load(){
  const id=(location.pathname.match(/\/t\/(\d+)/)||[])[1];
  let c;try{const r=await fetch("/tickets/api/case/"+id);if(!r.ok)throw new Error(r.status===404?"No ticket with that number.":"Could not load.");c=await r.json()}
  catch(e){$("title").textContent=e.message;return}
  document.title="#"+c.id+" "+c.title;$("no").textContent="#"+c.id+" · "+c.name;$("title").textContent=c.title;
  const f=c.fields,m=$("meta");
  m.append(chip("Status",c.closed?"Verified":f["Status"]),chip("Security",c.badges.sec+"/10"),chip("Priority",c.badges.pri+"/10"),
    chip("Parts",c.progress.done+"/"+c.progress.total));
  if(c.speed){const s=c.speed,lcp=s.lcp_ms==null?"":" · LCP "+(s.lcp_ms/1000).toFixed(1)+" s";
    m.append(chip("Speed (Lighthouse)",s.perf+"/100"+lcp+(s.signed_out_redirect?" · signed out: sign-in page":" · signed out")));
    // biggest Lighthouse saving on this page = what the ticket's page loses today (estimate, ms)
    if(s.slowest&&s.slowest.length)m.append(chip("Biggest saving",s.slowest[0].title+" ~"+(s.slowest[0].saves_ms/1000).toFixed(1)+" s"))}
  const sw=stopwatch(c.started,c.closed);if(sw)m.append(sw);
  const sc=Object.entries(c.scope).filter(([,v])=>v).map(([k,v])=>k+" "+v).join(", ");
  m.append(chip("Added after start",sc||"none"),chip("Problems hit",c.problems));
  // Overview: 4c work counters first
  const ov=el("div");
  if(typeof ticketMemo==="function"){ov.append(ticketMemo(c,{raw:true}))}
  else{if(c.work&&typeof workStrip==="function"){ov.append(el("h2",null,"Work so far"),workStrip(c.work),el("p","small","From Claude Code sessions that named this ticket (as of "+c.work_asof+"). Cost is API-equivalent. All pages: "));
    const a=el("a",null,"work by domain and page");a.href="/tickets/stats";ov.lastChild.append(a)}
  ov.append(dl([["Address",f["Address"]],["Area",f["Area"]],["Priority",f["Priority / Category"]],
    ["Effort",f["Effort / Need / Difficulty"]],["Device",f["Target Device / Env"]],["Issue",f["Issue"]],
    ["Reproduce",f["Reproduction Steps"]],["Done when",f["Acceptance Criteria"]],["Plan",f["Plan"]],["Gate",f["Verification Gate"]],
    ["Tags",c.tags.join(" ")],["Created",c.created],["Started",c.started||"not started"]]))}
  if(typeof ticketMemo!=="function"&&c.questions.length){ov.append(el("h2",null,"Questions for Jason"));const u=el("ul","log");
    c.questions.forEach(q=>{const li=el("li",null,q.q);li.append(el("div","small",q.a?"Answer: "+q.a:"Not answered"));u.append(li)});ov.append(u)}
  // Steps
  const st=el("div");
  if(c.parts.length){const o=el("ol","steps");c.parts.forEach(p=>{const li=el("li");
      const mk=el("span","mk"+(p.mark==="x"?" x":p.mark==="!"?" err":""),p.mark==="x"?"✓":String(p.n));mk.setAttribute("aria-hidden","true");
      const body=el("div");const word={" ":"not started","~":"started","x":"finished","-":"skipped","!":"error"}[p.mark];
      body.append(el("div",null,"Part "+p.n+"/"+p.of+" · "+p.phase+" ("+p.effort+"): "+p.text),
        el("div","small",word+(p.skills.length?" · skills: "+p.skills.join(" "):"")));
      li.append(mk,body);o.append(li)});st.append(o)}
  else st.append(empty("No parts yet. `tickets.py parts` scaffolds them."));
  // Notes: AI-assisted version on top, Jason's notes at the bottom (Jason 12-06)
  const nt=el("div");nt.append(el("h2",null,"AI-assisted log ("+c.ai.length+")"),c.ai.length?logList(c.ai):empty("None."),
    el("h2",null,"Jason's notes ("+c.jason.length+")"),c.jason.length?logList(c.jason):empty("None yet."));
  nt.append(noteForm(c));
  // Docs
  const dc=el("div"),w=c.work;dc.append(el("h2",null,"Tool and script runs"));
  if(w){const runs=w.tools.concat(w.scripts.map(([k,v])=>[k+" (script)",v]));const u=el("ul","log");
    runs.forEach(([k,v])=>u.append(el("li",null,v+"×  "+k)));dc.append(u,dl([["Sessions",String(w.sessions)],["Files made",String(w.made)],
    ["Files touched",String(w.files)],["Web searches",String(w.searches)],["Links used",String(w.links)]]))}
  else dc.append(empty("No recorded session named this ticket yet."));
  dc.append(el("h2",null,"Files"),dl([["Code notes",c.docs.code_file||"none"],["Affected files",c.docs.affected||"not recorded"]]));
  // Sources
  const so=el("div");
  if(c.sources.length){const u=el("ul","log");c.sources.forEach(s=>{if(!/^https?:\/\//.test(s))return;const a=el("a",null,s);a.href=s;a.rel="noopener noreferrer";a.target="_blank";const li=el("li");li.append(a);u.append(li)});so.append(u)}
  else so.append(empty("No links recorded in this ticket yet."));
  if(c.sources_used.length){so.append(el("h2",null,"Used during the work ("+c.sources_used.length+")"));const u=el("ul","log");
    c.sources_used.forEach(s=>{if(!/^https?:\/\//.test(s))return;const a=el("a",null,s);a.href=s;a.rel="noopener noreferrer";a.target="_blank";const li=el("li");li.append(a);u.append(li)});so.append(u)}
  const pi=picsTab(c);
  tabs([ov,st,nt,dc,so,pi]);
}
load();
"""
