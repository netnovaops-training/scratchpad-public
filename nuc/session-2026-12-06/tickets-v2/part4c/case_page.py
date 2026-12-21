#!/usr/bin/env python3
"""case_page.py - /todo/t/<ID>: one ticket as an IT case view (ticket v2, part 4b, first slice).

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 4/6, sub-part 4b. Jason's asks (2026-12-06):
  (c) case view at /todo/t/<ID>, served by todo_api (no new Caddy route, no static page), tabs that flip smoothly:
      Overview / Steps 1..n / Notes / Docs / Sources / Pictures.
  (e) Sources tab lists every link the fix used.
  4b add-on: stopwatch from the start, items added after the start counted by kind (UI, Feature, Security, Design,
      Efficiency) plus problems hit, AI version on top and Jason's notes at the bottom.
  4c (Jason 12-06): NO commit list. WAS a "Commits" list from `git log --grep NAME` in the Docs tab (4b slice 1);
      replaced by work_stats counters (time, tokens, cost, files, tool runs, +/- lines per language with a logo), the
      tool and script run counts in Docs, and the research links the ticket's sessions used added to Sources.
This slice is READ-ONLY. Not built yet (later 4b slices): the owner-only Technician notes editor (needs a POST
route + CSRF rules like todo_api's /api/answer), pictures upload, the closed-ticket PDF (part 5, on the Pi).

Served by todo_api.py on 127.0.0.1:8788 behind Caddy `handle_path /todo/*` (sign-in, Jason only). No new port.
    GET /t/<ID>          the page (ID = the ticket's permanent number, tickets/.next-id)
    GET /case.js         the page script (no inline script, so CSP script-src 'self')
    GET /api/case/<ID>   JSON for the page
Security: every ticket string reaches the page as JSON and is set with textContent, never innerHTML; links in the
Sources tab are only http(s) URLs found in the ticket text and open with rel=noopener noreferrer.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402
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
JASON_RE = re.compile(r"\((?:\d{4}-\d{2}-\d{2} )?Jason\)")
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
        "tags": tv.tags(t), "progress": tv.progress(t),
        "parts": tv.parts(t), "questions": t["questions"],
        "started": start, "created": next((h[9:].strip() for h in t["history"] if h.startswith("Created:")), ""),
        "scope": counts, "problems": problems,
        "ai": ai, "jason": jason,
        "work": ws.for_ticket(name) if ws else None, "work_asof": ws.asof() if ws else "",
        "docs": {"code_file": f"todo-code/{name}.md" if code.exists() else "",
                 "affected": f.get("Affected Files", "")},
        "sources": urls, "sources_used": used,
    }


def handle_get(path):
    """(code, body, ctype) for our paths, else None (todo_api falls through)."""
    m = re.fullmatch(r"/t/(\d{1,6})/?", path)
    if m:
        return 200, PAGE, "text/html"
    if path == "/case.js":
        return 200, JS, "text/javascript"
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
</style></head>
<body><main>
<div class="top"><a href="/todo/progress">&larr; All tickets</a><span id="no"></span></div>
<h1 id="title">Loading&hellip;</h1>
<div class="meta" id="meta"></div>
<div role="tablist" aria-label="Case sections" id="tabs"></div>
<div id="panels"></div>
<p class="small" id="err" role="status"></p>
</main><script src="/todo/work.js"></script><script src="/todo/case.js"></script></body></html>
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
async function load(){
  const id=(location.pathname.match(/\/t\/(\d+)/)||[])[1];
  let c;try{const r=await fetch("/todo/api/case/"+id);if(!r.ok)throw new Error(r.status===404?"No ticket with that number.":"Could not load.");c=await r.json()}
  catch(e){$("title").textContent=e.message;return}
  document.title="#"+c.id+" "+c.title;$("no").textContent="#"+c.id+" · "+c.name;$("title").textContent=c.title;
  const f=c.fields,m=$("meta");
  m.append(chip("Status",c.closed?"Verified":f["Status"]),chip("Security",c.badges.sec+"/10"),chip("Priority",c.badges.pri+"/10"),
    chip("Parts",c.progress.done+"/"+c.progress.total));
  const sw=stopwatch(c.started,c.closed);if(sw)m.append(sw);
  const sc=Object.entries(c.scope).filter(([,v])=>v).map(([k,v])=>k+" "+v).join(", ");
  m.append(chip("Added after start",sc||"none"),chip("Problems hit",c.problems));
  // Overview: 4c work counters first
  const ov=el("div");
  if(c.work){ov.append(el("h2",null,"Work so far"),workStrip(c.work),el("p","small","From Claude Code sessions that named this ticket (as of "+c.work_asof+"). Cost is API-equivalent. All pages: "),);
    const a=el("a",null,"work by domain and page");a.href="/todo/stats";ov.lastChild.append(a)}
  ov.append(dl([["Address",f["Address"]],["Area",f["Area"]],["Priority",f["Priority / Category"]],
    ["Effort",f["Effort / Need / Difficulty"]],["Device",f["Target Device / Env"]],["Issue",f["Issue"]],
    ["Reproduce",f["Reproduction Steps"]],["Done when",f["Acceptance Criteria"]],["Plan",f["Plan"]],["Gate",f["Verification Gate"]],
    ["Tags",c.tags.join(" ")],["Created",c.created],["Started",c.started||"not started"]]));
  if(c.questions.length){ov.append(el("h2",null,"Questions for Jason"));const u=el("ul","log");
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
  nt.append(el("p","small","Technician notes editor: not built yet (later 4b slice)."));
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
  const pi=el("div");pi.append(empty("No pictures yet."));
  tabs([ov,st,nt,dc,so,pi]);
}
load();
"""
