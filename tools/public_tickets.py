"""public_tickets.py - closed tickets as PUBLIC PDFs for the portfolio, scrubbed (2026-12-13).

Jason 12-13: "link the PDFs ... a few and complete and random a bit. Change important information to be confidential."
Reads each ticket file from the NUC (closed/ folder) plus its Resolved summary, replaces anything private with
"confidential" (scrub()), renders one page in the ticket app's Nova look (palette + Archivo / JetBrains Mono copied from
tickets-app/lean/app.css, not linked to it: the app reads live, unscrubbed tickets), and prints it through the Pi's
Gotenberg (publish_report.pdf, reused). Writes <out>/<slug>.pdf and <slug>.html (the html is for review only).

    py -3.14 D:/scratchpad/tools/public_tickets.py OUTDIR TICKET-NAME [TICKET-NAME ...]

Scrub rules (scrub): links (except the public Garden for All repo), emails, phone numbers, IPv4, Windows and Unix paths, private host names (any *.example.com
subdomain, tailnet, dynamic DNS, .local/.lan), people and machine names (NAMES), Proton Pass vault/item references,
pass:// refs, long hex (hashes, ids). "Affected Files" is replaced as a whole. After scrubbing, leftovers() re-checks
the text and the run fails if anything private-shaped is still there, so a missed pattern stops the PDF instead of
publishing it. OUTCOME 12-13: 5 tickets rendered, leftovers() clean, each PDF reviewed before publishing.
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from publish_report import pdf  # noqa: E402  the Pi Gotenberg call (ssh tunnel, -p 850)

NUC = "server@100.64.0.10"
C = "confidential"
NAMES = r"robin|davetta|pat|msdee|casey|kona|rusty|kara|maui|alex|supernova|ultranova|mom|grandma|jay|sonshine|USER"
RULES = [
    (r"https?://(?!github\.com/netnovaops-training/garden-for-all)\S+", f"[{C} link]"),
    (r"[\w.+-]+@[\w-]+(\.[\w-]+)+", C),
    (r"\+?1?[ -.]?\(?\d{3}\)?[ -.]\d{3}[ -.]\d{4}\b", C),
    (r"\b\d{1,3}(\.\d{1,3}){3}(/\d+)?(:\d+)?\b", C),
    (r"(?<![A-Za-z])[A-Za-z]:[/\\][^\s,;)]*", f"[{C} path]"),  # (?<!..): not the s:/ of https://
    (r"(?<![\w/])(~|/home|/mnt|/etc|/var|/opt|/srv|/data|/config|/usr|/run|/tmp|/volume\d|/music|/root)(/[^\s,;)]+)", f"[{C} path]"),  # needs a 2nd segment: "/home redesign" is a page name, not a path
    (r"\b[\w-]+(\.[\w-]+)*\.(example\.com|ts\.net|duckdns\.org|zapto\.org|ddns\.net|quickconnect\.to|local|lan)\b", f"[{C} host]"),
    (r"pass://\S+", C),
    (r"\bPass \([^)]*\)", f"Pass ({C})"),
    (r"\b(" + NAMES + r")('s)?\b", C),
    (r"\b[0-9a-f]{12,}\b", C),
    (r"\b[A-Z][A-Z0-9_]*(PASSWORD|TOKEN|SECRET|KEY|PASS)[A-Z0-9_]*\b", C),   # env var names of secrets
    (r"\b(192\.168|10\.\d{1,3}|100\.\d{1,3}|172\.\d{1,3})(\.\d{1,3})?\b", C),  # partial private addresses
    (r"\b\d{1,2}:\d{2}(\s?(ET|UTC))?\b|\b\d{1,2}(am|pm)\b|\b(?<=(Mon|Tue|Wed|Thu|Fri|Sat|Sun) )\d{1,2}h\b", f"[{C} time]"),  # maintenance windows / restart times (not "4h" effort sizes)
]
# Public timeline (12-13 review of the CVE-watch PDF): long "Review" notes named secret env vars, an open DB fault and
# exact maintenance times. Kept: only these entry kinds, each cut to one line.
HIST_KINDS = ("Created", "Status", "Part", "Closed")
HIST_MAX = 200
LEFT = re.compile(r"@[\w-]+\.\w|\b\d{1,3}(\.\d{1,3}){3}\b|(?<![A-Za-z])[A-Za-z]:[/\\]|(^|\s)~/|/home/|\.ts\.net|\b(" + NAMES + r")\b", re.I | re.M)


def scrub(t: str) -> str:
    """Replace every private-shaped part of one text with 'confidential'."""
    for pat, rep in RULES:
        t = re.sub(pat, rep, t, flags=re.I)
    return t


def leftovers(t: str) -> list:
    """Private-shaped bits still in scrubbed text (must be empty before a PDF is made)."""
    return [m.group(0) for m in LEFT.finditer(t)]


def fetch(name: str) -> tuple:
    """Ticket markdown + Resolved summary (dict or {}) from the NUC; read-only."""
    md = subprocess.run(["ssh", NUC, f"cat ~/nuc-homelab/tickets/closed/{name}.md"], capture_output=True, text=True,
                        check=True, encoding="utf-8").stdout
    tid = re.search(r"\*\*ID:\*\*\s*(\d+)", md)
    res = {}
    if tid:
        out = subprocess.run(["ssh", NUC, f"cat ~/ticket-stats/resolved/{tid.group(1)}.json 2>/dev/null"],
                             capture_output=True, text=True, encoding="utf-8").stdout
        res = json.loads(out) if out.strip() else {}
    return md, res


# 12-13 (Jason: "I wanted the graphs from the PDFs too"; chose "safe graphs"): only the numbers the graphs need leave
# the NUC. Dropped on purpose: the page key (a private host), finding names/rules/packages, open-finding COUNTS, total,
# and the Observatory grade. Kept: Lighthouse scores by date, and the 0-100 corner/severity scores at open vs close.
GRAPH_DUMP = r"""
import json, sys
sys.path.insert(0, "/home/user/learning-src")
import tickets_app
d = json.loads(tickets_app.ticket_json(int(sys.argv[1]))[1])
S = ("perf", "a11y", "bp", "seo")
h = [{"date": p["date"], "stamp": p.get("stamp"), **{k: p.get(k) for k in S}} for p in d.get("history") or []]
sp = d.get("speed") or {}
sp = {k: {"date": v["date"], "row": {s: v["row"].get(s) for s in S}} for k, v in sp.items() if v}
f = d.get("findings") or {}
side = lambda s: s and {"date": s["date"], "corners": s["corners"], "severity": s["severity"]}
f = f and {"corners": f["corners"], "severities": f["severities"], "closed": f.get("closed"),
           "at_open": side(f["at_open"]), "now": side(f["now"])}
print(json.dumps({"created": d["case"].get("created"), "closed": d.get("closed_on"), "history": h, "speed": sp, "findings": f}))
"""

# Runs the ticket app's own graphs.js (fetched read-only from the NUC) in headless Chromium and returns static SVG
# figures: the same drawing code as the app, so the PDF matches it. Hover <title> tooltips are removed (no hover in a PDF).
GRAPH_JS_CALL = r"""(G) => {
  const out = [];
  if (G.history.length >= 3) out.push(speedLine(G.history, G.created, G.closed));
  if (G.speed.open) out.push(speedBars(G.speed));
  const f = G.findings;
  if (f && f.now) {
    const o = f.at_open, n = f.now, same = o.date === n.date;
    const risk = v => Object.fromEntries(Object.entries(v || {}).map(([k, x]) => [k, x == null ? null : 100 - x]));
    const pick = k => same ? [{vals: risk(n[k]), cls: "now"}] : [{vals: risk(o[k]), cls: "open"}, {vals: risk(n[k]), cls: "now"}];
    const key = `<p class="glkey"><span class="k now"></span>${f.closed ? "At close" : "Now"}, ${esc(n.date)}${same ? "" : `<span class="k open"></span>At open, ${esc(o.date)}`}</p>`;
    out.push(`<div class="radars">${radar(f.corners, pick("corners"), "Where it stands (5 corners)")}${radar(f.severities.map(s => [s, SEVW[s]]), pick("severity"), "By severity", "Severity")}</div>${key}`);
  }
  return out.join("").replace(/<rect[^>]*class="ghit"[^>]*>[\s\S]*?<\/rect>/g, "").replace(/<title>[\s\S]*?<\/title>/g, "").replace(/ Hover a check for its numbers\./g, "");
}"""


# Tickets whose spider graphs are left out of the public PDF. 1094 (CVE watch): its radar at close showed Known vulns
# risk 95 / Critical 91 with no change, which tells the public the servers had unpatched critical CVEs (Jason OK'd 12-13).
NO_RADAR = {"1094"}


def graphs(tid: str) -> str:
    """Static SVG graphs for one ticket ('' when it has none)."""
    raw = subprocess.run(["ssh", NUC, f"python3 - {int(tid)}"], input=GRAPH_DUMP, capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout
    data = json.loads(raw)
    if str(int(tid)) in NO_RADAR:
        data["findings"] = None
    js =subprocess.run(["ssh", NUC, "cat ~/nuc-homelab/tickets-app/lean/graphs.js"], capture_output=True, text=True,
                        encoding="utf-8", check=True).stdout
    helpers = ('const esc = s => String(s ?? "").replace(/[&<>"\']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;","\'":"&#39;"}[c]));'
               'const ymd = d => /^\\d{8}$/.test(d || "") ? `${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6)}` : d || "";')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.add_script_tag(content=helpers + js)
        svg = p.evaluate(GRAPH_JS_CALL, data)
        b.close()
    return svg


GRAPH_CSS = """
:root{--g1:#6f98f5;--g2:#2fae77;--g3:#c98a28;--g4:#c977c9;--open-line:#8f88a6;--now-line:var(--gold2);--accent:var(--gold2);--mid:var(--left);--sans:Archivo,sans-serif}
.dim{color:var(--ink2)} .small{font-size:8pt}
.gfig{margin:0 0 12px;break-inside:avoid}
.gline{width:72%;height:auto;display:block;overflow:visible}
.gline .gl{stroke:var(--line);stroke-width:1} .gline .mk{stroke:var(--ink2);stroke-dasharray:3 3;stroke-width:1}
.gline .ax{font:500 9px var(--sans);fill:var(--ink2)} .gline .gat{font:600 9px var(--sans);fill:var(--ink2)}
.gline .gband{fill:#4cc47f14} .gline .gaxis,.gline .gtick{stroke:var(--ink2);stroke-width:1} .gline .glab{font:500 9px var(--sans);fill:var(--ink)} .gline .glv{font-weight:700}
.glegend{list-style:none;margin:6px 0 4px;padding:0;display:flex;flex-wrap:wrap;gap:6px 14px;font-size:8.5pt}
.glegend i{display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
.gbars{display:grid;gap:6px;margin:0 0 12px;font-size:8.5pt;break-inside:avoid}
.gbh,.gbr{display:grid;grid-template-columns:7.4rem 1fr 1fr;gap:10px;align-items:center} .gbh{color:var(--ink2);font-size:8pt}
.gb{position:relative;display:flex;align-items:center;gap:6px;min-width:0}
.gb i{display:block;height:9px;border-radius:5px;background:var(--now-line);flex:0 1 auto;max-width:70%}
.gb i.was{background:transparent;border:1.5px solid var(--open-line)}
.gb b{font-variant-numeric:tabular-nums;font-weight:600} .gb em{font-style:normal;font-size:8pt} .gb .up{color:var(--good)} .gb .dn{color:var(--bad)}
.radars{display:grid;grid-template-columns:1fr 1fr;gap:8px;break-inside:avoid}
.radar svg{width:100%;height:auto;display:block;overflow:visible}
.radar figcaption{text-align:center;font-weight:600;font-size:9pt;margin-top:2px}
.radar .rsub{display:block;font-weight:400;margin:2px 0 4px}
.radar .ring{fill:none;stroke:var(--line);stroke-width:1} .radar .spoke{stroke:var(--line);stroke-width:1}
.radar .rn{font:500 7px var(--sans);fill:var(--ink2)} .radar .ncdot{stroke:var(--ink2);stroke-dasharray:2 3}
.radar .shape{fill:none;stroke-width:2.2;stroke-linejoin:round}
.radar .shape.now{stroke:var(--now-line);fill:color-mix(in srgb,var(--now-line) 12%,transparent)}
.radar .shape.open{stroke:var(--open-line);stroke-dasharray:5 4}
.radar .rdot.now{fill:var(--now-line)} .radar .rdot.open{fill:var(--open-line)} .radar .rhit{fill:transparent}
.radar .rl{font:500 10px var(--sans);fill:var(--ink2)} .radar .rv{font-weight:700;fill:var(--ink)} .radar .rd{fill:var(--ink2)}
.rtab{margin:4px auto 0;border-collapse:collapse;font-size:8pt;font-weight:400;width:auto}
.rtab th,.rtab td{padding:1px 8px;width:auto;text-align:left} .rtab .good{color:var(--good)} .rtab .bad{color:var(--bad)}
.glkey{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;font-size:8.5pt;color:var(--ink2);margin:6px 0 10px}
.glkey .k{display:inline-block;width:22px;height:0;border-top:2.5px solid var(--now-line)} .glkey .k.open{border-top:2.5px dashed var(--open-line);margin-left:8px}
"""


def parse(md: str) -> dict:
    """Header fields, parts and history lines of one ticket file."""
    f = dict(re.findall(r"^- \*\*([^*]+):\*\*\s*(.*)$", md, re.M))
    sec = lambda h: (re.search(rf"^## {h}\n(.*?)(?=^## |\Z)", md, re.M | re.S) or [None, ""])[1]
    parts = re.findall(r"^- \[(x| )\] (.*)$", sec("Parts"), re.M)
    hist = re.findall(r"^- ([^:]+?):\s*(?:\(([^)]*)\))?\s*(.*)$", sec("History"), re.M)
    return {"f": f, "parts": parts, "hist": hist, "check": re.findall(r"^\s+- \[(x| )\] (.*)$", md, re.M)}


def render(name: str, md: str, res: dict, svg: str = "") -> str:
    """One scrubbed ticket page (HTML for Gotenberg); svg = graphs() output, placed after the fields table."""
    t = parse(md)
    f = t["f"]
    e = lambda s: html.escape(scrub(s or ""))
    results = [(k, d, x) for k, d, x in t["hist"] if k.startswith("Result")]
    state = lambda x: (re.match(r"(good|was-bad|left|bad)", x) or [None, "note"])[1]
    days = [d[:10] for _, d, _ in t["hist"] if re.match(r"\d{4}-\d{2}-\d{2}", d or "")]
    span = f"{min(days)} → {max(days)}" if days else "—"
    done = sum(1 for x, _ in t["parts"] if x == "x")
    counts = {s: sum(1 for _, _, x in results if state(x) == s) for s in ("good", "was-bad", "left")}
    metric = lambda v, k: f'<div class="m"><b>{v}</b><span>{k}</span></div>'
    rows = "".join(f"<tr><th>{html.escape(k)}</th><td>{e(f.get(k))}</td></tr>" for k in
                   ("Priority / Category", "Area", "Tags", "Effort / Need / Difficulty", "Target Device / Env") if f.get(k))
    files = len([x for x in (f.get("Affected Files") or "").split(",") if x.strip() and x.strip() != "Not recorded"])
    rows += f"<tr><th>Affected Files</th><td>[{C}: {files} files]</td></tr>" if files else ""
    block = lambda h, k: f"<h2>{h}</h2><p>{e(f.get(k))}</p>" if f.get(k) and f.get(k) != "Not recorded" else ""
    parts = "".join(f'<li class="{"on" if x == "x" else ""}">{e(p)}</li>' for x, p in t["parts"])
    checks = "".join(f'<li class="{"on" if x == "x" else ""}">{e(p)}</li>' for x, p in t["check"])
    badges = "".join(f'<li class="b {state(x)}"><i>{state(x)}</i>{e(re.sub(r"^(good|was-bad|left|bad)\s*#?\S*\s*", "", x))}</li>'
                     for _, _, x in results)
    cut = lambda s: s if len(s) <= HIST_MAX else s[:HIST_MAX].rsplit(" ", 1)[0] + " …"
    hist = "".join(f"<li><time>{html.escape((d or '')[:10])}</time><b>{e(k)}</b> {e(cut(scrub(x)))}</li>" for k, d, x in t["hist"]
                   if k.startswith(HIST_KINDS))
    resolved = ""
    if res:
        resolved = f'<h2>Resolved</h2><div class="res"><p><b>Fixed.</b> {e(res.get("fixed"))}</p>' + \
                   (f'<p><b>Not fixed.</b> {e(res.get("not_fixed"))}</p>' if res.get("not_fixed") else "") + "</div>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(f.get("Title"))}</title><style>
@font-face{{font-family:Archivo;font-weight:100 900;src:url(archivo-normal-latin.woff2) format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url(jetbrains-mono-normal-latin.woff2) format("woff2")}}
:root{{--bg:#120d22;--card:#1a1430;--ink:#ece8f2;--ink2:#b3adc4;--line:#2e2840;--chip:#ffffff12;--gold2:#e3cd92;
--good:#4cc47f;--bad:#ff6b7a;--left:#e6b73a}}
html,body{{background:var(--bg);color:var(--ink);margin:0;font:400 10.5pt/1.5 Archivo,system-ui,sans-serif}}
.pg{{padding:4px 6px}} .top{{display:flex;gap:8px;flex-wrap:wrap;font:400 8.5pt "JetBrains Mono",monospace;color:var(--ink2)}}
.pill{{border:1px solid var(--line);border-radius:999px;padding:2px 9px}} .pill.v{{color:var(--good);border-color:var(--good)}}
h1{{font:700 19pt/1.15 Archivo,sans-serif;margin:8px 0 12px}} h2{{font:700 11pt Archivo,sans-serif;color:var(--gold2);margin:16px 0 6px;break-after:avoid}}
.ms{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:6px 0 10px}}
.m{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 10px}}
.m b{{display:block;font:700 15pt Archivo,sans-serif;color:var(--gold2)}} .m span{{font-size:8.5pt;color:var(--ink2)}}
table{{border-collapse:collapse;width:100%;font-size:9.5pt}} th{{text-align:left;color:var(--ink2);font-weight:500;width:28%;padding:3px 8px 3px 0;vertical-align:top}} td{{padding:3px 0}}
p{{margin:0 0 6px;color:var(--ink)}} ul{{list-style:none;padding:0;margin:0}}
.parts li,.chk li{{padding:3px 0 3px 22px;position:relative;font-size:9.5pt;color:var(--ink2)}}
.parts li::before,.chk li::before{{content:"";position:absolute;left:0;top:6px;width:11px;height:11px;border:1.5px solid var(--line);border-radius:3px}}
.parts li.on::before,.chk li.on::before{{background:var(--good);border-color:var(--good)}}
.b{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:6px 10px;margin:0 0 5px;font-size:9.5pt}}
.b i{{font:600 7.5pt "JetBrains Mono",monospace;text-transform:uppercase;margin-right:8px;padding:1px 6px;border-radius:999px;font-style:normal}}
.b.good i{{background:#4cc47f26;color:var(--good)}} .b.was-bad i{{background:#ff6b7a26;color:var(--bad)}} .b.left i{{background:#e6b73a26;color:var(--left)}}
.res{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px}}
.hist li{{font-size:8.5pt;color:var(--ink2);padding:4px 0;border-top:1px solid var(--line);break-inside:avoid}}
.hist time{{font-family:"JetBrains Mono",monospace;color:var(--ink2);margin-right:8px}} .hist b{{color:var(--ink);font-weight:600}}
.foot{{margin-top:14px;font-size:8pt;color:var(--ink2)}}
{GRAPH_CSS}</style></head><body><div class="pg">
<div class="top"><span>T-{e(f.get("ID"))}</span><span class="pill v">{e(f.get("Status"))}</span><span class="pill">{e(f.get("Priority / Category"))}</span></div>
<h1>{e(f.get("Title"))}</h1>
<div class="ms">{metric(f"{done}/{len(t["parts"])}" if t["parts"] else "1/1", "parts done")}{metric(len(t["hist"]), "history entries")}{metric(f'{counts["good"] + counts["was-bad"]}', "results fixed")}{metric(counts["left"], "left, written down")}</div>
<table>{rows}<tr><th>Open to close</th><td>{span}</td></tr></table>
{f'<h2>Graphs</h2>{svg}' if svg else ""}
{block("Issue", "Issue")}{block("Done when", "Acceptance Criteria")}{block("Plan", "Plan")}{block("Verification gate", "Verification Gate")}
{f'<h2>Parts</h2><ul class="parts">{parts}</ul>' if parts else ""}
{f'<h2>Results</h2><ul>{badges}</ul>' if badges else ""}{resolved}
{f'<h2>Checklist</h2><ul class="chk">{checks}</ul>' if checks else ""}
<h2>Timeline</h2><ul class="hist">{hist}</ul>
<p class="foot">From Site Owner's own ticket system. Private details are replaced with "{C}". example.com/portfolio</p>
</div></body></html>"""


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    fonts = {fn: subprocess.run(["ssh", NUC, f"cat ~/nuc-homelab/tickets-app/lean/fonts/{fn}"], capture_output=True,
                                check=True).stdout for fn in ("archivo-normal-latin.woff2", "jetbrains-mono-normal-latin.woff2")}
    bad = 0
    for name in sys.argv[2:]:
        md, res = fetch(name)
        tid = re.search(r"\*\*ID:\*\*\s*(\d+)", md)
        page = render(name, md, res, graphs(tid.group(1)) if tid else "")
        text = re.sub(r"<[^>]+>", " ", page.split("</style>", 1)[1])
        left = leftovers(html.unescape(text))
        if left:
            print(name, "NOT MADE, still private-shaped:", sorted(set(left))[:12])
            bad += 1
            continue
        slug = re.sub(r"^P\d-", "", name)[:60].rstrip("-")
        (out / f"{slug}.html").write_text(page, encoding="utf-8")
        (out / f"{slug}.pdf").write_bytes(pdf(page, fonts))
        print(name, "->", f"{slug}.pdf")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
