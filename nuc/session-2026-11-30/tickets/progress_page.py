#!/usr/bin/env python3
"""progress_page.py - /todo/progress: every open ticket in one searchable, multi-sort table (Nova purple).

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 4. History of the asks (Jason 2026-12-06):
  1st: progress as a bar, red empty -> yellow half -> green done, tick marks per part, a sentence on highlight.
  2nd: "# for key words ... uniform and sortable" (tags), plus tech/app/machine/severity tags.
  3rd (this version): the button wall was misaligned -> ONE search box that understands #tags, apps and domains;
      a table whose columns sort, where the 1st clicked column is primary and the next ones secondary; a row opens
      the ticket; Nova purple; security shield and priority bolt as 1-10 scores on a red -> blue path, readable at a
      glance and not by color alone (/better-accessibility); spacing between groups of the primary sort.
Served by todo_api.py (127.0.0.1:8788) behind Caddy `handle_path /todo/*` (sign-in, Jason only). No new port.
    GET /progress              the page        (also /progress?q=%23api, or /progress#api: opens with that search)
    GET /api/progress          JSON rows
    GET /api/ticket/<NAME>     one ticket's Markdown, plain text (shown with textContent, never as HTML)
Read-only. Accessibility choices: real <table>, sort buttons inside <th> with aria-sort on the primary column,
the number is printed inside every colored badge (1.4.1), badge text/background pairs chosen for >= 4.5:1 in both
themes (ramp below), <dialog> + showModal() for the ticket (Escape closes, focus returns to the row button),
result count in a polite live region, :focus-visible rings in the accent color.
OUTCOME: see D:/scratchpad/nuc/session-2026-12-06/tickets-v2/README.md (part 4).
"""
import json
import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402


_CACHE = {"key": None, "json": ""}
# Stricter than todo_api's page-wide CSP: no inline script here (the JS is /progress.js), so an injected <script> in
# ticket text could not run even if a textContent rule were ever broken. perf_meter flagged 'unsafe-inline' 12-06.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def _key():
    """Changes whenever any ticket file changes (newest mtime + file count); ~1100 stats, a few ms."""
    files = list(tl.ROOT.glob("P*.md"))
    return (len(files), max((f.stat().st_mtime_ns for f in files), default=0))


def rows_json():
    """rows() as JSON, rebuilt only when a ticket changed. Before the cache: 3.2 s per load (12-06, 1001 tickets)."""
    k = _key()
    if _CACHE["key"] != k:
        _CACHE["json"], _CACHE["key"] = json.dumps(rows(), ensure_ascii=False, separators=(",", ":")), k
    return _CACHE["json"]


def rows():
    """One dict per open ticket. Default order (security, then priority) is applied on the page."""
    out = []
    for t in tl.all_tickets():
        f, g = t["fields"], tv.tag_groups(t)
        out.append({"id": int(f["ID"]) if f.get("ID", "").isdigit() else 0, "name": t["name"], "title": f.get("Title", ""), "address": tv.address(t) or ["(no address)"],
                    "groups": g, "tags": tv.tags(t), "progress": tv.progress(t), "where": tv.where(t),
                    "problem": f.get("Problem", ""), "sec": tv.sec_score(t), "pri": tv.pri_score(t),
                    "status": f.get("Status", ""), "effort": f.get("Effort / Need / Difficulty", "").split(" / ")[0]})
    return out


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tickets</title>
<style>
:root{--bg:#f6f5fb;--card:#fff;--ink:#1b1830;--dim:#5b5670;--accent:#5b3fd6;--on:#fff;--line:#e2dff0;--soft:#efeafd;
--empty:#e2dff0;--red:#b71c1c;--yellow:#8a5a00;--green:#1b5e20}
@media (prefers-color-scheme:dark){:root{--bg:#0b0a12;--card:#16141f;--ink:#ece9f5;--dim:#a9a3bd;--accent:#9b7bff;
--on:#0b0a12;--line:#2b2740;--soft:#221d36;--empty:#2b2740;--red:#ef5350;--yellow:#e0a800;--green:#4caf50}}
*{box-sizing:border-box}
body{margin:0;-webkit-font-smoothing:antialiased;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1440px;margin:0 auto;padding:20px 16px 40px}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 16px;margin-bottom:12px}
h1{font-size:1.3rem;margin:0;text-wrap:balance}
.kpi{color:var(--dim);font-size:.9rem}
.kpi b{color:var(--ink)}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.searchrow{display:flex;gap:8px;align-items:center;margin:8px 0 4px}
#q{flex:1;padding:11px 14px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);
font:inherit;font-size:16px}
button{font:inherit}
.ghost{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:10px;padding:10px 12px;
cursor:pointer;min-height:44px;transition:transform .12s ease-out}
.ghost:active{transform:scale(.96)}
.hint{color:var(--dim);font-size:.82rem;margin:4px 2px 10px}
.hint a{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.wrap{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow-x:auto}
table{border-collapse:collapse;width:100%;min-width:1060px;table-layout:fixed}
/* fixed layout: the browser sizes columns from this row only, not from all 200 rows (WebKit sort 193 ms -> see README) */
col.c-id{width:3.6rem}col.c-sec,col.c-pri{width:7.4rem}col.c-title{width:auto}col.c-prog{width:9rem}
col.c-area{width:9.5rem}col.c-tags{width:12rem}col.c-mach{width:5.5rem}
th{position:sticky;top:0;background:var(--card);text-align:left;font-size:.78rem;color:var(--dim);
font-weight:600;text-transform:uppercase;letter-spacing:.04em;border-bottom:1px solid var(--line);padding:0}
th button{all:unset;display:flex;gap:6px;align-items:center;padding:10px;min-height:40px;cursor:pointer;width:100%;box-sizing:border-box}
th button:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.ord{font-size:.7rem;background:var(--accent);color:var(--on);border-radius:999px;padding:0 6px;font-weight:700}
td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:middle}
tr.gap td{padding:14px 10px 6px;border-bottom:none;font-size:.78rem;color:var(--dim);font-weight:600;
text-transform:uppercase;letter-spacing:.04em;background:var(--bg)}
.sc{display:inline-flex;align-items:center;gap:4px;min-width:3.1rem;justify-content:center;border-radius:8px;
padding:3px 7px;font-weight:700;font-variant-numeric:tabular-nums;font-size:.9rem;box-shadow:inset 0 0 0 1px rgb(0 0 0/.18)}
.tt{all:unset;cursor:pointer;display:block;max-width:100%}
.tt:hover .t1{text-decoration:underline}
.tt:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.t1{display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.t2{display:block;color:var(--dim);font-size:.78rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pg{display:flex;align-items:center;gap:8px}
.bar{position:relative;flex:1;height:10px;border-radius:5px;background:var(--empty);overflow:hidden}
.fill{position:absolute;inset:0 auto 0 0;border-radius:5px}
.tick{position:absolute;top:0;bottom:0;width:2px;background:var(--card)}
.num{font-variant-numeric:tabular-nums;color:var(--dim);font-weight:600;text-align:right;width:3.5rem}
.pc{font-variant-numeric:tabular-nums;font-size:.82rem;min-width:3.6rem;text-align:right}
.area{font-size:.85rem;color:var(--dim);overflow-wrap:anywhere}
.tags{overflow:hidden}
.tags a{display:inline-block;margin:1px 4px 1px 0;font-size:.8rem;color:var(--accent);text-decoration:none;
padding:4px 8px;min-height:24px;border-radius:6px;background:var(--soft)}
.tags a:hover{text-decoration:underline}
dialog{border:1px solid var(--line);border-radius:14px;background:var(--card);color:var(--ink);width:min(820px,94vw);
max-height:86vh;padding:0}
dialog::backdrop{background:rgb(0 0 0/.45)}
.dh{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--line)}
.dh h2{font-size:1rem;margin:0}
#dbody{white-space:pre-wrap;font:13px/1.5 ui-monospace,Consolas,monospace;padding:14px 16px;margin:0;overflow:auto;max-height:70vh}
.more{text-align:center;padding:12px}
</style></head><body><main>
<header><h1>Tickets</h1><span class="kpi" id="kpi"></span></header>
<div class="searchrow">
 <label for="q" class="vh">Search tickets</label>
 <input id="q" type="search" autocomplete="off" spellcheck="false"
  placeholder="Search: #api, #hermes, abyss, sign-in, #pc #unfinished ...">
 <button class="ghost" id="reset" type="button">Reset sort</button>
</div>
<p class="hint">Words must all match: a number finds that ticket No., #tags, app, domain, page, name or title. Click a column to sort by it; click more
columns to add them as 2nd, 3rd sort; click again to flip. Quick: <a href="?q=%23unfinished">#unfinished</a>
<a href="?q=%23high">#high</a> <a href="?q=%23security">#security</a> <a href="?q=%23api">#api</a>
<a href="?q=%23blocked">#blocked</a></p>
<p class="hint" id="shown" role="status" aria-live="polite"></p>
<div class="wrap"><table><colgroup><col class="c-id"><col class="c-sec"><col class="c-pri"><col class="c-title">
<col class="c-prog"><col class="c-area"><col class="c-tags"><col class="c-mach"></colgroup><thead><tr id="hdr"></tr></thead><tbody id="tb"></tbody></table></div>
<div class="more"><button class="ghost" id="more" type="button" hidden>Show more</button></div>
<dialog id="dlg" aria-labelledby="dtitle"><div class="dh"><h2 id="dtitle"></h2>
<button class="ghost" id="dclose" type="button">Close</button></div><pre id="dbody"></pre></dialog>
<noscript>This page needs JavaScript. Same data: tickets.py progress</noscript>
</main>
<script src="/todo/progress.js" defer></script></body></html>"""

JS = r"""// Ramp 10 -> 1: red -> orange -> yellow -> blue. Each pair (background, text) is >= 4.5:1. 0 = done (green, check).
const RAMP={10:["#8e1b1b","#fff"],9:["#b3261e","#fff"],8:["#bf360c","#fff"],7:["#f57c00","#1b1830"],
6:["#f9a825","#1b1830"],5:["#fdd835","#1b1830"],4:["#c5e1f5","#1b1830"],3:["#90caf9","#1b1830"],
2:["#1e6fd9","#fff"],1:["#0d47a1","#fff"],0:["#2e7d32","#fff"]};
const COLS=[
 {k:"id",label:"No.",dflt:1,get:r=>r.id},
 {k:"sec",label:"Security",dflt:-1,get:r=>r.sec},
 {k:"pri",label:"Priority",dflt:-1,get:r=>r.pri},
 {k:"title",label:"Ticket",dflt:1,get:r=>r.title.toLowerCase()},
 {k:"prog",label:"Progress",dflt:-1,get:r=>r.progress.pct},
 {k:"area",label:"Area",dflt:1,get:r=>r.address.join(" > ").toLowerCase()},
 {k:"tags",label:"Tags",dflt:1,get:r=>r.tags[0]},
 {k:"machine",label:"Machine",dflt:1,get:r=>(r.groups.machine[0]||"~")}];
const DEF=[["sec",-1],["pri",-1]];
let DATA=[],SORT=DEF.map(x=>[...x]),LIMIT=200,lastBtn=null;
const $=id=>document.getElementById(id);
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function badge(n,kind){const [bg,fg]=RAMP[n];const s=el("span","sc");s.style.background=bg;s.style.color=fg;
 const icon=kind==="sec"?(n===0?"\u2713":"\u{1F6E1}\uFE0E"):"\u26A1\uFE0E";s.textContent=icon+" "+(n===0?"done":n);
 s.setAttribute("aria-label",(kind==="sec"?"Security ":"Priority ")+(n===0?"done":n+" of 10"));return s}
function bar(p){const w=el("div","pg");const b=el("div","bar");b.setAttribute("role","img");
 b.setAttribute("aria-label",p.done+" of "+p.total+" parts, "+p.pct+" percent");const f=el("div","fill");
 f.style.width=p.pct+"%";f.style.background="var(--"+p.color+")";b.append(f);
 for(let i=1;i<p.total;i++){const t=el("div","tick");t.style.left="calc("+(100*i/p.total)+"% - 1px)";b.append(t)}
 w.append(b,el("span","pc",p.done+"/"+p.total+" "+p.pct+"%"));return w}
function hay(r){return (r.name+" "+r.title+" "+r.address.join(" ")+" "+r.tags.join(" ")+" "+r.status+" "+r.problem).toLowerCase()}
function filt(){const q=$("q").value.trim().toLowerCase();if(!q)return DATA;const ws=q.split(/\s+/);
 return DATA.filter(r=>ws.every(w=>w.startsWith("#")?r.tags.includes(w):/^\d+$/.test(w)?r.id===+w:r._h.includes(w)))}
const COLBY=Object.fromEntries(COLS.map(c=>[c.k,c]));
function cmp(a,b){for(const [k,d] of SORT){const c=COLBY[k];const x=c.get(a),y=c.get(b);
 if(x<y)return -d;if(x>y)return d}return a.name<b.name?-1:1}
function head(){const h=$("hdr");h.replaceChildren();COLS.forEach(c=>{const th=el("th");th.scope="col";
 const i=SORT.findIndex(s=>s[0]===c.k);if(i===0)th.setAttribute("aria-sort",SORT[0][1]>0?"ascending":"descending");
 const b=el("button");b.type="button";b.append(el("span",null,c.label));
 if(i>=0){b.append(el("span",null,SORT[i][1]>0?"\u25B2":"\u25BC"));const o=el("span","ord",String(i+1));
  o.setAttribute("aria-label","sort "+(i+1));b.append(o)}
 b.onclick=()=>{const j=SORT.findIndex(s=>s[0]===c.k);if(j<0)SORT.push([c.k,c.dflt]);else SORT[j][1]*=-1;
  if(SORT.length>4)SORT.shift();draw();focusHead(c.k)};th.append(b);h.append(th)})}
function focusHead(k){const i=COLS.findIndex(c=>c.k===k);const b=$("hdr").children[i].querySelector("button");if(b)b.focus()}
function gapLabel(r){const k=SORT[0][0],c=COLS.find(x=>x.k===k),v=c.get(r);
 if(k==="id")return null;if(k==="sec")return v===0?"Security: done":"Security "+v;if(k==="pri")return "Priority "+v;
 if(k==="prog")return v>=100?"Done":v>=50?"Half or more":v>0?"Started":"Not started";
 if(k==="area")return r.address[0];if(k==="machine")return v==="~"?"No machine":v;if(k==="tags")return r.tags[0];return null}
const ROWS=new Map();   // name -> <tr>, built once; sorting and searching only reorder (WebKit sort was 217 ms)
function draw(){head();const rows=filt().sort(cmp);const tb=$("tb");const frag=document.createDocumentFragment();let last=null;
 rows.slice(0,LIMIT).forEach(r=>{const g=gapLabel(r);if(g&&g!==last){const tr=el("tr","gap");const td=el("td",null,g);
   td.colSpan=COLS.length;tr.append(td);frag.append(tr);last=g}
  frag.append(rowEl(r))});
 tb.replaceChildren(frag);
 $("shown").textContent=rows.length+" of "+DATA.length+" tickets"+(rows.length>LIMIT?" (first "+LIMIT+" shown)":"");
 $("more").hidden=rows.length<=LIMIT}
function rowEl(r){if(ROWS.has(r.name))return ROWS.get(r.name);
  const tr=el("tr");const n=el("td","num",String(r.id||"—"));const a=el("td");a.append(badge(r.sec,"sec"));const b=el("td");b.append(badge(r.pri,"pri"));
  const t=el("td");const btn=el("button","tt");btn.type="button";btn.append(el("span","t1",r.title),el("span","t2",r.name));
  btn.title=r.where+(r.problem?" \u2014 "+r.problem:"");btn.onclick=()=>openT(r,btn);t.append(btn);
  const p=el("td");p.append(bar(r.progress));const ar=el("td","area",r.address.join(" \u203A "));
  const tg=el("td","tags");r.tags.slice(0,3).forEach(x=>{const l=el("a",null,x);l.href="?q="+encodeURIComponent(x);
   l.onclick=e=>{e.preventDefault();setQ(x)};tg.append(l)});
  const m=el("td","area",r.groups.machine.join(" ")||"\u2014");tr.append(n,a,b,t,p,ar,tg,m);ROWS.set(r.name,tr);return tr}
function setQ(q){$("q").value=q;LIMIT=200;history.replaceState(null,"","?q="+encodeURIComponent(q));draw();$("q").focus()}
async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;$("dbody").textContent="Loading\u2026";$("dlg").showModal();
 try{const x=await fetch("/todo/api/ticket/"+encodeURIComponent(r.name));$("dbody").textContent=x.ok?await x.text():"Could not load."}
 catch(e){$("dbody").textContent="Could not load."}}
$("dclose").onclick=()=>$("dlg").close();$("dlg").addEventListener("close",()=>{if(lastBtn)lastBtn.focus()});
$("reset").onclick=()=>{SORT=DEF.map(x=>[...x]);draw()};$("more").onclick=()=>{LIMIT+=300;draw()};
let tmr;$("q").addEventListener("input",()=>{clearTimeout(tmr);tmr=setTimeout(()=>{LIMIT=200;
 history.replaceState(null,"",$("q").value?"?q="+encodeURIComponent($("q").value):location.pathname);draw()},120)});
fetch("/todo/api/progress").then(r=>r.json()).then(d=>{DATA=d;DATA.forEach(r=>r._h=hay(r));
 const hi=d.filter(r=>r.sec>=8).length,un=d.filter(r=>r.tags.includes("#unfinished")).length;
 let pd=0,pt=0;d.forEach(r=>{pd+=r.progress.done;pt+=r.progress.total});
 $("kpi").replaceChildren();[["open",d.length],["security 8+",hi],["unfinished",un],["parts done",pd+"/"+pt]]
  .forEach(([k,v],i)=>{if(i)$("kpi").append(" \u00B7 ");$("kpi").append(el("b",null,String(v))," "+k)});
 const u=new URLSearchParams(location.search).get("q")||(location.hash.length>1?"#"+decodeURIComponent(location.hash.slice(1)):"");
 if(u)$("q").value=u;draw()}).catch(()=>{$("shown").textContent="Could not load the list."});
"""


def handle_get(path):
    """(code, body, ctype) for our paths, else None (todo_api.py falls through to its own routes)."""
    if path in ("/progress", "/progress/"):
        return 200, PAGE, "text/html"
    if path == "/progress.js":
        return 200, JS, "text/javascript"
    if path == "/api/progress":
        return 200, rows_json(), "application/json"
    if path.startswith("/api/ticket/"):
        name = path[len("/api/ticket/"):]
        if not tl.NAME_RE.match(name):                 # only real ticket names reach the file system
            return 400, '{"error":"bad name"}', "application/json"
        try:
            return 200, tl.read(name)["text"], "text/plain"
        except tl.TicketError:
            return 404, '{"error":"not found"}', "application/json"
    return None


def _warm():
    """Build the cache once at start-up so the first visitor does not pay the ~1.7 s cold build."""
    try:
        rows_json()
    except Exception:  # noqa: BLE001  (a warm-up failure must never stop todo_api from starting)
        pass


threading.Thread(target=_warm, daemon=True).start()
