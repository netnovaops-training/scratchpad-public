#!/usr/bin/env python3
"""work_stats.py - per-ticket work counters and the /todo/stats roll-up (ticket v2, part 4c).

Ticket: P2-OPS-ticket-system-v2-parts-1-n, part 4/6, sub-part 4c. Jason's asks (2026-12-06):
  - NO commit list on a ticket. Instead small counters with a logo and +/- numbers: lines added/removed per language
    (py, bash, js, css, caddy ...), files touched, how many times each tool/script ran, tokens, time (and cost).
  - Rolled up per domain > page, to see which page took the most changes, tokens and time.
  - Metrics page: chat time per ticket and file access counts.
Data: ~/ticket-stats/legacy/tickets.json, built on the PC by D:/scratchpad/tools/ticket_stats/legacy_recover.py from
the Claude Code session logs (work is credited to the ticket a session last named; earlier work is "legacy:<session>").
Refreshed by that folder's refresh.sh (re-run + scp). This module only READS it; a missing or bad file = no counters,
never an error page.

Served by todo_api.py (127.0.0.1:8788) behind Caddy `handle_path /todo/*` (sign-in, Jason only). No new port.
    GET /stats        the roll-up page          GET /stats.js   its script
    GET /work.js      shared counter strip (also used by the case view)
    GET /api/stats    JSON for the page
Privacy: the page is owner-only; still, only counts leave this module, plus the last two parts of file paths for the
file access list (full PC paths, links and chat text stay in the JSON file). All strings reach the page as JSON and
are set with textContent.
"""
import collections
import json
import pathlib
import re
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab" / "bin"))
import tickets_lib as tl  # noqa: E402
import tickets_v2 as tv  # noqa: E402

STATS = pathlib.Path.home() / "ticket-stats" / "legacy" / "tickets.json"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
_DATA = {"mtime": None, "d": {}}
_ROLL = {"key": None, "json": ""}
ID_LINE = re.compile(r"^- \*\*ID:\*\*\s*(\d+)\s*$", re.M)
# The recovery regex caught links like "https://$h/auth/..." from shell scripts: only real host names are shown.
GOOD_URL = re.compile(r"^https?://[A-Za-z0-9.-]+(?::\d+)?(?:[/?#]\S*)?$")


def data():
    """tickets.json as a dict, re-read only when the file changes. {} when missing or unreadable."""
    try:
        m = STATS.stat().st_mtime_ns
    except OSError:
        _DATA["mtime"], _DATA["d"] = None, {}
        return {}
    if _DATA["mtime"] != m:
        try:
            _DATA["d"] = json.loads(STATS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _DATA["d"] = {}
        _DATA["mtime"] = m
    return _DATA["d"]


def asof():
    """When tickets.json was last refreshed, local time, or ''."""
    try:
        return datetime.fromtimestamp(STATS.stat().st_mtime, tl.TZ).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


def short_tool(name):
    """mcp__claude_ai_Gmail__search_threads -> Gmail search_threads; built-in tools unchanged."""
    if name.startswith("mcp__"):
        parts = name.split("__")
        srv = parts[1].replace("claude_ai_", "").replace("plugin_", "")
        return f"{srv} {parts[-1]}" if len(parts) > 2 else srv
    return name


def summary(r):
    """Compact counters for one tickets.json record (all counts; no paths, no links)."""
    lines = {k: [int(v[0]), int(v[1])] for k, v in (r.get("lines") or {}).items()}
    files = set(r.get("made") or []) | set(r.get("files_edited") or [])
    tools = collections.Counter({short_tool(k): v for k, v in (r.get("tools") or {}).items()})
    return {"min": int(r.get("active_min") or 0), "tokens": int(r.get("tokens_total") or 0),
            "cost": float(r.get("cost_usd") or 0), "lines": lines,
            "plus": sum(v[0] for v in lines.values()), "minus": sum(v[1] for v in lines.values()),
            "files": len(files), "made": len(set(r.get("made") or [])),
            "runs": sum(tools.values()), "tools": tools.most_common(8),
            "scripts": collections.Counter(r.get("scripts") or {}).most_common(6),
            "links": len(r.get("links") or []), "searches": len(r.get("searches") or []),
            "sessions": len(r.get("sessions") or [])}


def for_ticket(name):
    """Counters for one ticket name, or None when no recovered session named it."""
    r = data().get(name)
    return summary(r) if r else None


def links_for(name):
    """Research links the ticket's sessions used (already redacted on the PC), real hosts only."""
    r = data().get(name) or {}
    return sorted(u for u in (r.get("links") or []) if GOOD_URL.match(u))


def _add(tot, s):
    """Sum summary s into the running total tot (same keys; tools/scripts dropped from roll-ups)."""
    for k in ("min", "tokens", "cost", "plus", "minus", "files", "runs", "links", "sessions"):
        tot[k] = tot.get(k, 0) + s[k]
    lines = tot.setdefault("lines", {})
    for lang, (p, m) in s["lines"].items():
        cur = lines.setdefault(lang, [0, 0])
        cur[0] += p
        cur[1] += m
    tot["n"] = tot.get("n", 0) + 1
    return tot


def domain_of(addr):
    """(domain, page) the way /todo/progress numbers domains: a example.com ticket's domain is its subdomain
    or page (address[1]); any other area (NUC, Backups ...) is its own domain. Page = the next level, or '(whole)'."""
    if not addr:
        return "(no address)", "(whole)"
    if addr[0] == "example.com" and len(addr) > 1:
        return addr[1], addr[2] if len(addr) > 2 else "(whole)"
    return addr[0], addr[1] if len(addr) > 1 else "(whole)"


def _tickets_key():
    """Changes when any open or closed ticket file changes (count + newest mtime)."""
    files = list(tl.ROOT.glob("P*.md")) + list(tl.CLOSED.glob("P*.md"))
    return (len(files), max((f.stat().st_mtime_ns for f in files), default=0))


def rollup():
    """Everything /stats shows: domains > pages > tickets with summed counters, the #legacy block, the busiest
    tickets by chat time, and file access counts. Cached until a ticket or tickets.json changes."""
    d = data()
    tix = {t["name"]: t for t in tl.all_tickets(closed=True)}
    doms = {}
    legacy = {}
    for name, r in d.items():
        s = summary(r)
        if name.startswith("legacy:"):
            _add(legacy, s)
            continue
        t = tix.get(name)
        dom, page = domain_of(tv.address(t)) if t else ("(renamed or unknown ticket)", "(whole)")
        web = bool(t and (tv.address(t) or [""])[0] == "example.com")
        D = doms.setdefault(dom, {"key": dom, "web": web, "tot": {}, "pages": {}})
        P = D["pages"].setdefault(page, {"key": page, "tot": {}, "tickets": []})
        _add(D["tot"], s)
        _add(P["tot"], s)
        f = t["fields"] if t else {}
        P["tickets"].append({"id": int(f["ID"]) if f.get("ID", "").isdigit() else 0, "name": name,
                             "title": f.get("Title", ""), "closed": bool(t and t["closed"]), "w": s})
    for D in doms.values():
        D["pages"] = sorted(D["pages"].values(), key=lambda p: -p["tot"]["cost"])
        for P in D["pages"]:
            P["tickets"].sort(key=lambda x: -x["w"]["cost"])
    flat = [x for D in doms.values() for P in D["pages"] for x in P["tickets"]]
    reads = collections.Counter()
    for r in d.values():
        for path, n in (r.get("files_read") or {}).items():
            reads["/".join(re.split(r"[\\/]+", path)[-2:])] += n
    grand = dict.fromkeys(("min", "tokens", "cost", "plus", "minus", "files", "runs"), 0)
    for D in doms.values():
        for k in ("min", "tokens", "cost", "plus", "minus", "files", "runs"):
            grand[k] += D["tot"][k]
    return {"asof": asof(), "grand": grand, "legacy": legacy,
            "domains": sorted(doms.values(), key=lambda D: -D["tot"]["cost"]),
            "chat": [{"id": x["id"], "name": x["name"], "title": x["title"], "min": x["w"]["min"],
                      "sessions": x["w"]["sessions"]} for x in sorted(flat, key=lambda x: -x["w"]["min"])[:40]],
            "reads": reads.most_common(40)}


def rollup_json():
    """rollup() as JSON, rebuilt only when a ticket file or tickets.json changed."""
    data()
    k = (_tickets_key(), _DATA["mtime"])
    if _ROLL["key"] != k:
        _ROLL["json"], _ROLL["key"] = json.dumps(rollup(), ensure_ascii=False, separators=(",", ":")), k
    return _ROLL["json"]


def handle_get(path):
    """(code, body, ctype) for our paths, else None (todo_api falls through)."""
    if path in ("/stats", "/stats/"):
        return 200, PAGE, "text/html"
    if path == "/stats.js":
        return 200, STATS_JS, "text/javascript"
    if path == "/work.js":
        return 200, WORK_JS, "text/javascript"
    if path == "/api/stats":
        return 200, rollup_json(), "application/json"
    return None


# Shared by /stats and the case view. Language "logo" = a colored square (GitHub linguist colors) + the short name;
# the name is always printed, so color is never the only cue.
WORK_JS = r"""
"use strict";
const LANG_C={py:"#3572A5",bash:"#89e051",js:"#f1e05a",ts:"#3178c6",css:"#563d7c",html:"#e34c26",md:"#083fa1",
 json:"#8a8a8a",rust:"#dea584",powershell:"#5391FE",yaml:"#cb171e",caddy:"#1f88c0",docker:"#384d54",toml:"#9c4221",
 sql:"#e38c00",cmd:"#C1F12E",txt:"#9e9e9e",other:"#9e9e9e"};
function wEl(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function fmtMin(m){m=Math.round(m||0);return m<60?m+"m":Math.floor(m/60)+"h "+String(m%60).padStart(2,"0")+"m"}
function fmtN(n){n=n||0;return n>=1e9?(n/1e9).toFixed(1)+"B":n>=1e6?(n/1e6).toFixed(1)+"M":n>=1e3?(n/1e3).toFixed(1)+"k":String(n)}
function fmtUsd(n){return "$"+(n||0).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
function langBadge(lang,p,m){const b=wEl("span","wl");const sq=wEl("i");sq.style.background=LANG_C[lang]||"#9e9e9e";
 b.append(sq,wEl("span",null,lang+" "),wEl("span","wp","+"+fmtN(p)),wEl("span","wm","\u2212"+fmtN(m)));
 b.title=lang+": "+p+" lines added, "+m+" removed";return b}
function workStrip(w){const s=wEl("div","wstrip");
 [["\u23F1\uFE0E",fmtMin(w.min),"Active chat time"],["\u25CE",fmtN(w.tokens),"Tokens"],["$",fmtUsd(w.cost).slice(1),"API-equivalent cost"],
  ["\u{1F5CE}\uFE0E",w.files,"Files touched (made or edited)"],["\u2699\uFE0E",w.runs,"Tool runs"]].forEach(([g,v,t])=>{
  const c=wEl("span","wc");c.title=t;c.setAttribute("aria-label",t+": "+v);c.append(wEl("span","wg",g),String(v));s.append(c)});
 Object.entries(w.lines||{}).sort((a,b)=>(b[1][0]+b[1][1])-(a[1][0]+a[1][1])).forEach(([l,[p,m]])=>s.append(langBadge(l,p,m)));
 return s}
const WORK_CSS=".wstrip{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}.wc,.wl{display:inline-flex;align-items:center;gap:4px;"+
 "border:1px solid var(--line);background:var(--card);border-radius:8px;padding:2px 8px;font-size:.8rem;font-variant-numeric:tabular-nums}"+
 ".wg{color:var(--dim)}.wl i{width:.7em;height:.7em;border-radius:2px;display:inline-block}.wp{color:var(--green)}.wm{color:var(--red)}";
(()=>{const st=document.createElement("style");st.textContent=WORK_CSS;document.head.append(st)})();
"""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Work by page</title>
<style>
:root{--bg:#f6f5fb;--card:#fff;--ink:#1b1830;--dim:#5b5670;--accent:#5b3fd6;--line:#e2dff0;--soft:#efeafd;--red:#b71c1c;--green:#1b5e20}
@media (prefers-color-scheme:dark){:root{--bg:#0b0a12;--card:#16141f;--ink:#ece9f5;--dim:#a9a3bd;--accent:#9b7bff;
--line:#2b2740;--soft:#221d36;--red:#ef5350;--green:#4caf50}}
*{box-sizing:border-box}
body{margin:0;-webkit-font-smoothing:antialiased;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1000px;margin:0 auto;padding:16px 14px 48px}
a{color:var(--accent)}:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
h1{font-size:1.25rem;margin:6px 0}h2{font-size:1.05rem;margin:22px 0 6px}
.small{color:var(--dim);font-size:.82rem}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
select{font:inherit;padding:4px 8px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink);min-height:32px}
details{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:6px 0}
details details{border-radius:10px;margin:6px 10px;background:var(--bg)}
summary{cursor:pointer;padding:8px 12px;list-style:none}summary::-webkit-details-marker{display:none}
summary .nm{font-weight:650;overflow-wrap:anywhere}summary .nm::before{content:"\25B8  ";color:var(--dim)}
details[open]>summary .nm::before{content:"\25BE  "}
.tk{padding:6px 12px;border-top:1px solid var(--line)}.tk a{overflow-wrap:anywhere}
.closed{color:var(--dim);font-size:.75rem;margin-left:6px}
ol.rank{padding-left:1.6rem;margin:0}ol.rank li{padding:3px 0;overflow-wrap:anywhere}
.num{font-variant-numeric:tabular-nums;color:var(--dim);margin-left:6px;white-space:nowrap}
</style></head>
<body><main>
<p class="small"><a href="/tickets/progress">&larr; All tickets</a></p>
<h1>Work by domain and page</h1>
<p class="small" id="asof"></p>
<div id="grand"></div>
<div class="bar"><label for="sort">Sort by</label><select id="sort"><option value="cost">Cost</option><option value="tokens">Tokens</option>
<option value="min">Time</option><option value="plus">Lines added</option><option value="files">Files touched</option><option value="runs">Tool runs</option></select></div>
<div id="doms" aria-live="polite"></div>
<h2>Before tickets were named (#legacy)</h2><div id="legacy"></div>
<h2>Chat time per ticket (top 40)</h2><ol class="rank" id="chat"></ol>
<h2>Most-read files (top 40)</h2><ol class="rank" id="reads"></ol>
</main><script src="/tickets/work.js"></script><script src="/tickets/stats.js"></script></body></html>
"""

STATS_JS = r"""
"use strict";
let J;const $=id=>document.getElementById(id);
function head(name,w,extra){const s=wEl("summary");const n=wEl("div","nm",name);if(extra)n.append(wEl("span","num",extra));s.append(n,workStrip(w));return s}
function ticket(x){const d=wEl("div","tk");const a=wEl("a",null,(x.id?"#"+x.id+" ":"")+(x.title||x.name));
 if(x.id)a.href="/tickets/t/"+x.id;else a.removeAttribute("href");d.append(a);if(x.closed)d.append(wEl("span","closed","closed"));d.append(workStrip(x.w));return d}
function draw(){const k=$("sort").value,by=(a,b)=>(b.tot||b.w)[k]-(a.tot||a.w)[k],box=$("doms");box.replaceChildren();
 J.domains.slice().sort(by).forEach(D=>{const dd=wEl("details");dd.append(head(D.key,D.tot,D.tot.n+" tickets"));
  D.pages.slice().sort(by).forEach(P=>{if(D.pages.length===1&&P.key==="(whole)"){P.tickets.slice().sort(by).forEach(x=>dd.append(ticket(x)));return}
   const pd=wEl("details");pd.append(head(P.key,P.tot,P.tot.n+" tickets"));P.tickets.slice().sort(by).forEach(x=>pd.append(ticket(x)));dd.append(pd)});
  box.append(dd)})}
fetch("/tickets/api/stats").then(r=>r.json()).then(j=>{J=j;
 $("asof").textContent=j.asof?"Recovered from Claude Code session logs; data as of "+j.asof+". Cost is API-equivalent, not a bill.":"No work data yet (run refresh.sh on the PC).";
 $("grand").append(workStrip(j.grand));
 $("legacy").append(j.legacy.n?workStrip(j.legacy):wEl("p","small","None."));
 if(j.legacy.n)$("legacy").append(wEl("p","small",j.legacy.n+" sessions did work before naming any ticket."));
 j.chat.forEach(c=>{const li=wEl("li");const a=wEl("a",null,c.title||c.name);if(c.id)a.href="/tickets/t/"+c.id;li.append(a,wEl("span","num",fmtMin(c.min)+" \u00B7 "+c.sessions+" sessions"));$("chat").append(li)});
 j.reads.forEach(([f,n])=>{const li=wEl("li",null,f);li.append(wEl("span","num",n+"\u00D7"));$("reads").append(li)});
 $("sort").onchange=draw;draw()}).catch(()=>{$("asof").textContent="Could not load."});
"""
