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
import tickets_time as tt  # noqa: E402  (4b: stopwatch + growth)
import tickets_perf as tp  # noqa: E402  (2026-12-07: Lighthouse speed badge)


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
        _CACHE["json"], _CACHE["key"] = json.dumps({"rows": rows(), "master": master()}, ensure_ascii=False,
                                                   separators=(",", ":")), k
    return _CACHE["json"]


def master():
    """4b master sub-step counter: scope added after start, over open AND closed tickets (cached with the rows)."""
    return tt.master(tl.all_tickets(closed=True))


def rows():
    """One dict per open ticket. Default order (security, then priority) is applied on the page."""
    out = []
    for t in tl.all_tickets():
        f, g = t["fields"], tv.tag_groups(t)
        out.append({"id": int(f["ID"]) if f.get("ID", "").isdigit() else 0, "name": t["name"], "title": f.get("Title", ""), "address": tv.address(t) or ["(no address)"],
                    "groups": g, "tags": tv.tags(t), "progress": tv.progress(t), "where": tv.where(t),
                    "problem": f.get("Problem", ""), "sec": tv.sec_score(t), "pri": tv.pri_score(t), "speed": (tp.perf(t) or {}).get("perf"),
                    "status": f.get("Status", ""), "effort": f.get("Effort / Need / Difficulty", "").split(" / ")[0],
                    "time": tt.timing(t), "grow": tt.growth(t)})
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
header .links{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:.9rem}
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
col.c-id{width:3.6rem}col.c-sec,col.c-pri{width:7.4rem}col.c-title{width:auto}col.c-prog{width:11rem}
col.c-area{width:11rem}col.c-tags{width:12rem}col.c-mach{width:5.5rem}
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
#dbody{padding:14px 16px;margin:0;overflow:auto;max-height:78vh}  /* 12-07: memo, WAS raw Markdown in a pre */
.more{text-align:center;padding:12px}
/* 4b stopwatch line under the progress bar: total, working, +added after start */
.sw{display:block;font-size:.74rem;color:var(--dim);font-variant-numeric:tabular-nums;margin-top:3px}
.sw[hidden]{display:none}
.sw b{color:var(--ink);font-weight:600}.sw .up{color:var(--yellow);font-weight:700}
.sw .live{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--green);margin-right:3px;vertical-align:middle}
/* Part 4a (12-06): domain badge = space glyph + number. Domains are numbered by ticket count (1 = most tickets);
   hover/long-press title names the domain; web domains link to the site, other areas filter the list. */
.dom{display:inline-flex;align-items:center;gap:3px;text-decoration:none;color:var(--ink);font-weight:700;
font-variant-numeric:tabular-nums;font-size:.85rem;padding:3px 7px 3px 4px;border-radius:999px;background:var(--soft);
min-height:24px;vertical-align:middle}
.dom svg{width:18px;height:18px;flex:none}
.dom:hover{box-shadow:inset 0 0 0 1px var(--accent)}
.dtx{margin-left:6px;font-size:.82rem;color:var(--dim)}
#msort{display:none;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink);
font:inherit;font-size:16px;min-height:44px}
@media (max-width:760px){#msort{display:block;max-width:100%;min-width:0}#reset{display:none}main{padding:12px 10px 32px}.hint.long{display:none}}
/* Phone: the table turns into stacked rows that never scroll sideways (container query on .wrap, not the viewport).
   Line 1: No., shield, bolt, domain badge. Line 2: title (2 lines max). Line 3: progress bar + first tag. */
.wrap{container-type:inline-size}
@container (width < 760px){
 table{min-width:0;table-layout:auto}
 table,tbody,tr,td{display:block}
 thead,colgroup{display:none}
 tbody tr:not(.gap){display:grid;grid-template-columns:auto auto auto 1fr auto;grid-template-areas:
  "num sec pri . dom" "ttl ttl ttl ttl ttl" "prg prg prg prg tag";gap:4px 8px;align-items:center;padding:9px 12px;
  border-bottom:1px solid var(--line)}
 td{padding:0;border:0}
 td.num{grid-area:num;width:auto;text-align:left}
 td.c-sec{grid-area:sec}td.c-pri{grid-area:pri}
 td.c-dom{grid-area:dom}
 td.c-ttl .t2{display:none}
 td.c-dom .dtx,td.c-mach{display:none}
 td.c-ttl{grid-area:ttl;min-width:0}
 td.c-ttl .t1{white-space:normal;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2}
 td.c-prg{grid-area:prg;min-width:0}
 td.tags{grid-area:tag;justify-self:end;white-space:nowrap}
 td.tags a:nth-child(n+2){display:none}
 .sc{min-width:0;font-size:.82rem;padding:2px 6px}
 tr.gap td{padding:12px 12px 4px}
}
</style></head><body><main>
<header><h1>Tickets</h1><span class="kpi" id="kpi"></span><nav class="links" aria-label="Ticket pages"><a href="/tickets/new/">New ticket</a> <a href="/tickets/stats">Work by page</a> <a href="/tickets/done">Done list</a> <a href="/tickets/list">Old list</a></nav></header>
<div class="searchrow">
 <label for="q" class="vh">Search tickets</label>
 <input id="q" type="search" autocomplete="off" spellcheck="false"
  placeholder="Search: #api, #hermes, abyss, sign-in, #pc #unfinished ...">
 <button class="ghost" id="reset" type="button">Reset sort</button>
 <label for="msort" class="vh">Sort by</label>
 <select id="msort"><option value="sec">Security</option><option value="pri">Priority</option><option value="speed">Speed (slowest first)</option>
  <option value="id">No.</option><option value="prog">Progress</option><option value="area">Domain</option>
  <option value="title">A-Z</option></select>
</div>
<p class="hint long">Words must all match: a number finds that ticket No., @2 finds domain 2, #tags, app, domain, page, name or title. Click a column to sort by it; click more
columns to add them as 2nd, 3rd sort; click again to flip. Quick: <a href="?q=%23unfinished">#unfinished</a>
<a href="?q=%23high">#high</a> <a href="?q=%23security">#security</a> <a href="?q=%23api">#api</a>
<a href="?q=%23blocked">#blocked</a></p>
<p class="hint" id="shown" role="status" aria-live="polite"></p>
<div class="wrap"><table><colgroup><col class="c-id"><col class="c-sec"><col class="c-pri"><col class="c-title">
<col class="c-prog"><col class="c-area"><col class="c-tags"><col class="c-mach"></colgroup><thead><tr id="hdr"></tr></thead><tbody id="tb"></tbody></table></div>
<div class="more"><button class="ghost" id="more" type="button" hidden>Show more</button></div>
<dialog id="dlg" aria-labelledby="dtitle"><div class="dh"><h2 id="dtitle"></h2>
<button class="ghost" id="dclose" type="button">Close</button></div><div id="dbody"></div></dialog>
<noscript>This page needs JavaScript. Same data: tickets.py progress</noscript>
</main>
<link rel="stylesheet" href="/tickets/memo.css"><script src="/tickets/work.js" defer></script><script src="/tickets/memo.js" defer></script><script src="/tickets/progress.js" defer></script></body></html>"""

JS = r"""// Ramp 10 -> 1: red -> orange -> yellow -> blue. Each pair (background, text) is >= 4.5:1. 0 = done (green, check).
const RAMP={10:["#8e1b1b","#fff"],9:["#b3261e","#fff"],8:["#bf360c","#fff"],7:["#f57c00","#1b1830"],
6:["#f9a825","#1b1830"],5:["#fdd835","#1b1830"],4:["#c5e1f5","#1b1830"],3:["#90caf9","#1b1830"],
2:["#1e6fd9","#fff"],1:["#0d47a1","#fff"],0:["#2e7d32","#fff"]};
const COLS=[
 {k:"id",label:"No.",dflt:1,get:r=>r.id},
 {k:"sec",label:"Security",dflt:-1,get:r=>r.sec},
 {k:"pri",label:"Priority",dflt:-1,get:r=>r.pri},
 {k:"speed",label:"Speed",dflt:1,get:r=>r.speed==null?999:r.speed},
 {k:"title",label:"Ticket",dflt:1,get:r=>r.title.toLowerCase()},
 {k:"prog",label:"Progress",dflt:-1,get:r=>r.progress.pct},
 {k:"area",label:"Domain",dflt:1,get:r=>r._dn},
 {k:"tags",label:"Tags",dflt:1,get:r=>r.tags[0]},
 {k:"machine",label:"Machine",dflt:1,get:r=>(r.groups.machine[0]||"~")}];
const DEF=[["sec",-1],["pri",-1]];
let DATA=[],SORT=DEF.map(x=>[...x]),LIMIT=200,lastBtn=null;
const $=id=>document.getElementById(id);
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function badge(n,kind){const [bg,fg]=RAMP[n];const s=el("span","sc");s.style.background=bg;s.style.color=fg;
 const icon=kind==="sec"?(n===0?"\u2713":"\u{1F6E1}\uFE0E"):"\u26A1\uFE0E";s.textContent=icon+" "+(n===0?"done":n);
 s.setAttribute("aria-label",(kind==="sec"?"Security ":"Priority ")+(n===0?"done":n+" of 10"));return s}
/* 2026-12-07: Lighthouse performance of the ticket's page (Chrome, mobile, signed out); bands 90/50 as Lighthouse.
   Text + aria-label carry the number, so the colour is never the only signal. */
function speedBadge(n){const s=el("span","sc");const [bg,fg]=n>=90?["#2e7d32","#fff"]:n>=50?["#b45309","#fff"]:["#b71c1c","#fff"];
 s.style.background=bg;s.style.color=fg;s.style.marginInlineStart="4px";s.textContent="\u{1F680}\uFE0E "+n;
 s.setAttribute("aria-label","Page speed "+n+" of 100 (Lighthouse, signed out)");return s}
function bar(p){const w=el("div","pg");const b=el("div","bar");b.setAttribute("role","img");
 b.setAttribute("aria-label",p.done+" of "+p.total+" parts, "+p.pct+" percent");const f=el("div","fill");
 f.style.width=p.pct+"%";f.style.background="var(--"+p.color+")";b.append(f);
 for(let i=1;i<p.total;i++){const t=el("div","tick");t.style.left="calc("+(100*i/p.total)+"% - 1px)";b.append(t)}
 w.append(b,el("span","pc",p.done+"/"+p.total+" "+p.pct+"%"));return w}
// Domains (4a): a example.com ticket's domain is its subdomain/page (address[1]); others use their area
// (PC, NUC, Backups ...). Numbered by ticket count, most tickets = 1, so the busiest domains get the low numbers.
const SUBS=new Set(["peewee","bloodline","studio","tandoor","dj","homebox","llm","dashboard","cloud","office","n8n",
 "watch","push","media","go","grab","abyss","sandbox","torrent","drop","nights","collage","test","tour","help","msdee"]);
const MACH=new Set(["PC","NUC","Pi","NAS"]);
function domKey(r){const a=r.address;return a[0]==="example.com"&&a[1]?a[1]:a[0]}
// Web domain = any example.com page. Its link: the subdomain if Caddy has one, else the path on the main site
// (sign-in lives at /auth/, checked 12-06: /auth/ 302, /sign-in 404). Non-web areas return null (badge filters).
const PATHS={"sign-in":"/auth/","todo":"/tickets/progress"};
function domUrl(k,web){if(!web)return null;const w=k.split(" ")[0];if(k.startsWith("/"))return "https://example.com/";
 if(SUBS.has(w))return "https://"+w+".example.com/";if(w==="todo")return PATHS.todo;
 return "https://example.com"+(PATHS[w]||"/"+w+"/")}
const NS="http://www.w3.org/2000/svg";
function svg(parts){const s=document.createElementNS(NS,"svg");s.setAttribute("viewBox","0 0 20 20");s.setAttribute("aria-hidden","true");
 parts.forEach(([t,a])=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);s.append(e)});return s}
// Space glyphs: ringed planet = web domain, satellite = machine, star = any other area. Hue per domain number.
function glyph(k,n,web){const h=(n*47)%360,c="hsl("+h+" 70% 55%)";
 if(web)return svg([["circle",{cx:10,cy:10,r:5.5,fill:c}],["ellipse",{cx:10,cy:10,rx:9,ry:3,fill:"none",stroke:c,"stroke-width":1.4,transform:"rotate(-20 10 10)"}]]);
 if(MACH.has(k))return svg([["rect",{x:7,y:7,width:6,height:6,rx:1,fill:c}],["rect",{x:1,y:8,width:5,height:4,fill:c,opacity:.7}],["rect",{x:14,y:8,width:5,height:4,fill:c,opacity:.7}]]);
 return svg([["path",{d:"M10 1.5l2.3 5.6 6 .5-4.6 3.9 1.4 5.9L10 14.3l-5.1 3.1 1.4-5.9L1.7 7.6l6-.5z",fill:c}]])}
let DOMS=new Map();   // key -> {n, count}
function numberDomains(){const c=new Map();DATA.forEach(r=>{const k=domKey(r);c.set(k,(c.get(k)||0)+1)});
 [...c.entries()].sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:1)).forEach(([k,v],i)=>DOMS.set(k,{n:i+1,count:v}));
 DATA.forEach(r=>{r._dk=domKey(r);r._dn=DOMS.get(r._dk).n})}
function domBadge(r){const d=DOMS.get(r._dk),web=r._dk!==r.address[0],u=domUrl(r._dk,web);const a=el("a","dom");a.append(glyph(r._dk,d.n,web),String(d.n));
 const where=(web?"example.com \u203A ":"")+r._dk;
 a.title=d.n+" \u00B7 "+where+" ("+d.count+" tickets)"+(u?" \u2014 opens the site":" \u2014 shows only this domain");
 a.setAttribute("aria-label","Domain "+d.n+": "+where);
 if(u){a.href=u;if(!u.startsWith("/")){a.target="_blank";a.rel="noopener"}}
 else{a.href="?q="+encodeURIComponent("@"+d.n);a.onclick=e=>{e.preventDefault();setQ("@"+d.n)}}return a}
// 4b: "8h 37m total \u00B7 2h 10m working \u00B7 +8 added" (only once work started). Dot = clock running.
function fmt(m){if(m<60)return m+"m";const h=Math.floor(m/60),mm=m%60;if(h<24)return h+"h "+String(mm).padStart(2,"0")+"m";
 return Math.floor(h/24)+"d "+(h%24)+"h"}
function stopwatch(r){const s=el("span","sw");const tm=r.time;if(!tm||!tm.started){s.hidden=true;return s}
 if(tm.running){const d=el("span","live");d.setAttribute("aria-hidden","true");s.append(d)}
 s.append(el("b",null,"\u23F1\uFE0E "+fmt(tm.work_min)),(" work \u00B7 "+fmt(tm.total_min)+" total"));
 const g=r.grow;if(g&&g.total){s.append(" \u00B7 ",el("span","up","+"+g.total))}
 const k=g?Object.entries(g).filter(([a,v])=>v&&a!=="total").map(([a,v])=>a+" "+v).join(", "):"";
 s.title="Started "+tm.started+(tm.running?" (running)":"")+". Working time pauses while Blocked or waiting."+(k?" Added after start: "+k:"");
 return s}
function hay(r){return (r.name+" "+r.title+" "+r.address.join(" ")+" "+r.tags.join(" ")+" "+r.status+" "+r.problem).toLowerCase()}
function filt(){const q=$("q").value.trim().toLowerCase();if(!q)return DATA;const ws=q.split(/\s+/);
 return DATA.filter(r=>ws.every(w=>w.startsWith("#")?r.tags.includes(w):/^@\d+$/.test(w)?r._dn===+w.slice(1):/^\d+$/.test(w)?r.id===+w:r._h.includes(w)))}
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
 if(k==="area")return r._dn+" \u00B7 "+r._dk;if(k==="machine")return v==="~"?"No machine":v;if(k==="tags")return r.tags[0];return null}
const ROWS=new Map();   // name -> <tr>, built once; sorting and searching only reorder (WebKit sort was 217 ms)
function draw(){head();const rows=filt().sort(cmp);const tb=$("tb");const frag=document.createDocumentFragment();let last=null;
 rows.slice(0,LIMIT).forEach(r=>{const g=gapLabel(r);if(g&&g!==last){const tr=el("tr","gap");const td=el("td",null,g);
   td.colSpan=COLS.length;tr.append(td);frag.append(tr);last=g}
  frag.append(rowEl(r))});
 tb.replaceChildren(frag);
 $("shown").textContent=rows.length+" of "+DATA.length+" tickets"+(rows.length>LIMIT?" (first "+LIMIT+" shown)":"");
 $("more").hidden=rows.length<=LIMIT}
function rowEl(r){if(ROWS.has(r.name))return ROWS.get(r.name);
  const tr=el("tr");const n=el("td","num",String(r.id||"\u2014"));const a=el("td","c-sec");a.append(badge(r.sec,"sec"));const b=el("td","c-pri");b.append(badge(r.pri,"pri"));if(r.speed!=null)b.append(speedBadge(r.speed));
  const t=el("td","c-ttl");const btn=el("button","tt");btn.type="button";btn.append(el("span","t1",r.title),el("span","t2",r.name));
  btn.title=r.where+(r.problem?" \u2014 "+r.problem:"");btn.onclick=()=>openT(r,btn);t.append(btn);
  const p=el("td","c-prg");p.append(bar(r.progress),stopwatch(r));const ar=el("td","area c-dom");ar.append(domBadge(r),el("span","dtx",r._dk));
  const tg=el("td","tags");r.tags.slice(0,3).forEach(x=>{const l=el("a",null,x);l.href="?q="+encodeURIComponent(x);
   l.onclick=e=>{e.preventDefault();setQ(x)};tg.append(l)});
  const m=el("td","area c-mach",r.groups.machine.join(" ")||"\u2014");tr.append(n,a,b,t,p,ar,tg,m);ROWS.set(r.name,tr);return tr}
function setQ(q){$("q").value=q;LIMIT=200;history.replaceState(null,"","?q="+encodeURIComponent(q));draw();$("q").focus()}
async function openT(r,btn){lastBtn=btn;$("dtitle").textContent=r.title;$("dbody").textContent="Loading\u2026";$("dlg").showModal();
 // 12-07 (Jason): a human memo, not the AI Markdown. The Markdown is still there under "Show AI text".
 try{if(r.id&&typeof ticketMemo==="function"){const x=await fetch("/tickets/api/case/"+r.id);
    if(x.ok){$("dbody").replaceChildren(ticketMemo(await x.json(),{compact:true,raw:true}));return}}
   const x=await fetch("/tickets/api/ticket/"+encodeURIComponent(r.name));const pre=el("pre","mraw");pre.textContent=x.ok?await x.text():"Could not load.";$("dbody").replaceChildren(pre)}
 catch(e){$("dbody").textContent="Could not load."}}
$("dclose").onclick=()=>$("dlg").close();$("dlg").addEventListener("close",()=>{if(lastBtn)lastBtn.focus()});
$("reset").onclick=()=>{SORT=DEF.map(x=>[...x]);$("msort").value="sec";draw()};
$("msort").onchange=e=>{const k=e.target.value;SORT=k==="sec"?DEF.map(x=>[...x]):[[k,COLBY[k].dflt]];draw()};$("more").onclick=()=>{LIMIT+=300;draw()};
let tmr;$("q").addEventListener("input",()=>{clearTimeout(tmr);tmr=setTimeout(()=>{LIMIT=200;
 history.replaceState(null,"",$("q").value?"?q="+encodeURIComponent($("q").value):location.pathname);draw()},120)});
fetch("/tickets/api/progress").then(r=>r.json()).then(j=>{const d=j.rows;DATA=d;numberDomains();DATA.forEach(r=>r._h=hay(r)+" "+r._dk.toLowerCase());
 const hi=d.filter(r=>r.sec>=8).length,un=d.filter(r=>r.tags.includes("#unfinished")).length;
 let pd=0,pt=0;d.forEach(r=>{pd+=r.progress.done;pt+=r.progress.total});
 $("kpi").replaceChildren();[["open",d.length],["security 8+",hi],["unfinished",un],["parts done",pd+"/"+pt],["sub-steps added",j.master]]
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
