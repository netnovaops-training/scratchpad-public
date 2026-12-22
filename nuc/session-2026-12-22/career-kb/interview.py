#!/usr/bin/env python3
"""interview.py (12-22, NUC cron nightly): practice questions + work timeline for the My jobs card.
Every example is a line already proven in library-<who>.json or a story from a dated commit note; a missing id stops the
build. GitHub numbers are read live (public projects only). No AI writes anything here."""
import datetime as dt, html, json, re, subprocess, sys
from pathlib import Path
import interview_data as D
T = Path(__file__).resolve().parent; REPOS = {"garden-for-all": "Garden for All", "sprout-pals": "Sprout Pals", "portfolio": "Portfolio", "Toolbox": "Toolbox"}
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
def gh(p, q):
    r = subprocess.run(["gh", "api", f"repos/netnovaops-training/{p}", "--jq", q], capture_output=True, text=True, timeout=60)
    if r.returncode: raise OSError("GitHub did not answer")
    return r.stdout.strip()
def builds():
    """Public build logs: automatic checks run and passed, releases, first and last build. Keeps the last good numbers when GitHub is off."""
    c = T / "interview-builds.json"
    try:
        rows = [{"name": n, "runs": int(gh(f"{r}/actions/runs?per_page=1", ".total_count")), "passed": int(gh(f"{r}/actions/runs?per_page=1&status=success", ".total_count")),
                 "releases": int(gh(f"{r}/releases?per_page=100", "length")), "link": f"github.com/netnovaops-training/{r}"} for r, n in REPOS.items()]
        c.write_text(json.dumps({"at": dt.date.today().isoformat(), "rows": rows})); return {"at": dt.date.today().isoformat(), "rows": rows}
    except (OSError, ValueError, subprocess.SubprocessError):
        return json.loads(c.read_text()) if c.is_file() else {"at": "", "rows": []}
def past(who):
    """Interviews found in the person's own email. Private: the file is never in git."""
    f = T / "interview-past.json"
    return json.loads(f.read_text(encoding="utf-8")).get(who, []) if f.is_file() else []
def start(s):
    """'Sep 2021 - Dec 2023' or '2005 - 2007' -> sort key and label. No year = undated."""
    m = re.match(r"(?:([A-Z][a-z]{2})\w* )?((?:19|20)\d\d)", s)
    return f"{m[2]}-{MON[m[1]]:02d}" if m and m[1] else (m[2] if m else "")
def build(who, lib):
    proof = {b["id"]: (b["t"], j["title"] + ", " + j["org"].split(",")[0]) for j in lib["jobs"] for b in j["bullets"]}; qs = []
    for g, rows in D.Q[who].items():
        for kind, q, checks, know, ids, src in rows:
            ex = []
            for i in ids.split():
                if i.startswith("story:"): s = D.STORIES[i[6:]]; ex.append({"text": s[0], "where": "Story, " + s[1]})
                else: ex.append({"text": proof[i][0], "where": proof[i][1]})
            qs.append({"for": g, "kind": kind, "q": q, "checks": checks, "know": know, "examples": ex, "source": D.S[src]})
    line = [{"when": start(j["dates"]), "label": j["dates"], "what": f"{j['title']}, {j['org']}", "kind": "work", "src": "career library"} for j in lib["jobs"]]
    line += [{"when": a, "label": a, "what": b, "kind": "school", "src": c} for a, b, c in D.SCHOOL[who]]
    if who == "jason": line += [{"when": a, "label": a, "what": b, "kind": "home lab", "src": c} for a, b, c in D.HOME]
    for x in line:
        if re.fullmatch(r"\d{4}-\d\d(-\d\d)?", x["label"]):
            p = [int(v) for v in x["label"].split("-")]; x["label"] = f"{list(MON)[p[1]-1]} " + (f"{p[2]}, " if len(p) > 2 else "") + str(p[0])
    line.sort(key=lambda x: (x["when"] or "0"), reverse=True)
    return {"questions": qs, "stories": [dict(zip(("title", "when", "situation", "action", "result"), s[:5])) for s in D.STORIES.values()] if who == "jason" else [],
            "timeline": line, "builds": builds() if who == "jason" else {"rows": []}, "past": past(who), "made": dt.date.today().isoformat()}
NOTE = "I planned, directed and tested this work. AI coding tools wrote most of the code."
CSS = "@page{size:Letter;margin:.7in .8in}body{font:11.5pt/1.4 'Times New Roman','Liberation Serif',serif;color:#000;margin:0}h1{font-size:22pt;margin:0}h2{font-size:14pt;margin:16px 0 4px;border-bottom:1px solid #1f3a5f;color:#1f3a5f;break-after:avoid}h3{font-size:11.5pt;margin:9px 0 1px;break-after:avoid}p{margin:2px 0}.q{break-inside:avoid}.m{color:#333;font-size:10.5pt}table{border-collapse:collapse;width:100%}td{padding:4px 8px 4px 0;vertical-align:top;border-bottom:1px solid #ccc}td:first-child{white-space:nowrap;width:1.6in}tr{break-inside:avoid}.w{height:.5in;border-bottom:1px solid #999}"
def page(title, body): return f"<!doctype html><html lang=en><meta charset=utf-8><title>{html.escape(title)}</title><style>{CSS}</style><body>{body}</body></html>"
def q_html(name, d):
    e = html.escape; out = [f"<h1>Interview practice</h1><p>{e(name)}. Say each answer out loud in four steps: what was happening, what your job was, what you did, how it ended.</p>"]; g = ""
    for q in d["questions"]:
        if q["for"] != g: g = q["for"]; out.append(f"<h2>{e(g)}</h2>")
        out.append(f"<div class=q><h3>{e(q['q'])}</h3><p class=m>{'Soft skill' if q['kind'] == 'soft' else 'Hard skill'}. They check: {e(q['checks'])}.</p><p>{e(q['know'])}</p>" + "".join(f"<p><b>Your example:</b> {e(x['text'])} <span class=m>({e(x['where'])})</span></p>" for x in q["examples"]) + ("" if q["examples"] else "<p><b>Your example:</b> nothing on file yet. Write one:</p><div class=w></div>") + "</div>")
    if d["stories"]:
        out.append(f"<h2>True stories to tell</h2><p class=m>{NOTE} Say so if they ask, and be ready to explain each step.</p>")
        out += [f"<div class=q><h3>{e(s['title'])} ({e(s['when'])})</h3><p><b>What was happening:</b> {e(s['situation'])}</p><p><b>What was done:</b> {e(s['action'])}</p><p><b>How it ended:</b> {e(s['result'])}</p></div>" for s in d["stories"]]
    return page("Interview practice", "".join(out) + "<h2>Where the questions come from</h2>" + "".join(f"<p class=m>{e(u)}</p>" for u in sorted({q["source"] for q in d["questions"]})))
def t_html(name, d):
    e = html.escape; out = [f"<h1>{e(name)}</h1><p>Work timeline, newest first</p>"]
    for k, h in (("home lab", "Independent IT projects (unpaid)"), ("work", "Jobs"), ("school", "School and certificates")):
        rows = [x for x in d["timeline"] if x["kind"] == k]
        if rows: out.append(f"<h2>{h}</h2>" + (f"<p class=m>{NOTE}</p>" if k == "home lab" else "") + "<table>" + "".join(f"<tr><td>{e(x['label'])}</td><td>{e(x['what'])}</td></tr>" for x in rows) + "</table>")
        if k == "home lab" and d["builds"]["rows"]: out.append(f"<h2>Public build logs on GitHub, as of {e(d['builds']['at'])}</h2><table>" + "".join(f"<tr><td>{e(b['name'])}</td><td>{b['runs']:,} automatic checks run, {b['passed']:,} passed" + (f", {b['releases']} releases" if b["releases"] else "") + f"<br><span class=m>{e(b['link'])}</span></td></tr>" for b in d["builds"]["rows"]) + "</table>")
    return page("Work timeline", "".join(out))
def main():
    import packs
    for who in ("jason", "mom"):
        f = T / f"library-{who}.json"
        if not f.is_file(): continue
        L = json.loads(f.read_text(encoding="utf-8")); d = build(who, L); o = packs.PDFS / who / "_interview"; o.mkdir(parents=True, exist_ok=True, mode=0o700)
        (o / "interview.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        for n, h in (("practice", q_html), ("timeline", t_html)): (o / f"{n}.pdf").write_bytes(packs.pdf(h(L["name"], d)))
        print(json.dumps({"who": who, "questions": len(d["questions"]), "soft": sum(q["kind"] == "soft" for q in d["questions"]), "no_example": sum(not q["examples"] for q in d["questions"]), "timeline": len(d["timeline"]), "builds": len(d["builds"]["rows"])}))
if __name__ == "__main__": main()
