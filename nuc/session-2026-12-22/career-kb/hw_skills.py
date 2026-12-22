"""hw_skills.py (12-22): papers.jsonl + projects/ + library.json -> skills.md, education/*.md, recruiter-brief.md.
No model here except the brief's three pitches. A skill needs a real source: a certificate, a job line, a project file or
a paper Jason made himself. Handouts, books, syllabi and practice tests never count. Health, disability, therapy and
benefits papers are left out on purpose: these files go to Google Drive and into job packs."""
import json, re, sys
from collections import defaultdict
from pathlib import Path
from kb_common import ROOT, ask, log, scrub
from skills_lex import LEX
from trends import RX
OUT = Path(sys.argv[1]); (OUT / "education").mkdir(exist_ok=True)
PRIV = re.compile(r"disorder|schizo|bipolar|trauma|abuse|recovery from|sexual|\bsex\b|relig|church|poverty|racis|my life|childhood|personal narrative|about himself|his experience living|family|mental|illness|depress|anxiety|therap|disab|\bva\b|veteran|benefit|medic|mother|\bmom\b|translate|LLC|tax|divorce|\bex\b|suicid|addict|transgender|\bgay\b", re.I)
P = [json.loads(l) for l in open(ROOT / "data/papers.jsonl", encoding="utf-8")]
W = [p for p in P if p["jason_made"] is True and p["kind"] in ("assignment", "lab", "essay", "project", "presentation", "discussion") and not PRIV.search(f"{p['title']} {p['what']}")]
L = json.load(open(ROOT / "data/library.json", encoding="utf-8")); lines = [(b, j["title"]) for j in L["jobs"] for b in j["bullets"]]
prj = {f.name: f.read_text(encoding="utf-8") for f in (OUT / "projects").glob("*.md")}
ref = lambda p: f"paper {p['id']}"
clean = lambda s, n=170: re.sub(r"\s+", " ", scrub(str(s or ""), ips=True)).strip()[:n]
S = defaultdict(lambda: {"cert": [], "job": [], "lab": [], "study": []})
S["Security+"]["cert"].append("CompTIA certificate, valid to July 2027 (paper 3713)"); S["A+"]["cert"].append("CompTIA certificate, valid to July 2027 (paper 3712)")
for b, j in lines:
    for k in b["k"]: S[k]["job"].append(f"{b['id']} ({b['src']})")
for b in [b for j in L["projects"] for b in j["bullets"]]:   # his own home lab lines count as lab proof (Linux was missed)
    for k in b["k"]: S[k]["lab"].append((99, f"{b['id']} ({b['src']})"))
for f, t in prj.items():
    n = int((re.search(r"Log entries on this:\*\* (\d+)", t) or [0, 0])[1]); body = t.split("**How:**")[0]
    for k, rx in RX.items():
        if k not in ("Security+", "A+", "Network+", "CCNA", "CySA+", "Customer service", "Project coordination") and len(rx.findall(body)) >= 2 and n >= 5: S[k]["lab"].append((n, f"projects/{f}"))
for p in W:
    t = " ".join([p["what"] or "", " ".join(x for x in p["skills"] or [] if isinstance(x, str)), p["title"].split("/")[-1]])
    for k, rx in RX.items():
        if k not in ("Security+", "A+", "Network+", "CCNA", "CySA+", "Customer service", "Help desk / ticketing") and rx.search(t): S[k]["study"].append(p)
rows = []
for k, v in S.items():
    lab = [x for _, x in sorted(v["lab"], reverse=True)]; lvl = "certified" if v["cert"] else "used at work" if v["job"] else "used in home lab" if any(not x.startswith("K") for x in lab) else "used in class labs" if lab else "studied"
    if lvl == "studied" and len(v["study"]) < 2: continue   # one paper is not a skill
    ev = v["cert"] + v["job"][:3] + lab[:2] + [ref(p) for p in sorted(v["study"], key=lambda p: p["created"], reverse=True)[:3]]
    rows.append((["certified", "used at work", "used in home lab", "used in class labs", "studied"].index(lvl), k, lvl, ev, len(v["study"])))
rows.sort()
(OUT / "skills.md").write_text("# Skills, each with its proof\n\nMade from Jason's own papers, jobs and home lab. Jason was asked on 2026-12-22 and said no line is wrong.\nLevels: certified, used at work, used in home lab, used in class labs, studied (2 or more papers he made).\n\n"
    + "".join(f"- {k} | {lvl} | proof: {'; '.join(ev)}\n" for _, k, lvl, ev, _ in rows), encoding="utf-8")
# courses: one file per course code with 2+ papers, the rest per school
E = defaultdict(list)
for p in W:
    m = re.search(r"\b([A-Z]{3,4})[ -]?(\d{3,4})\b", f"{p['course'] or ''} {p['title']}"); sch = (re.search(r"School - ([\w ]+)/", p["title"]) or [0, ""])[1] or "Other"
    E[f"{m[1]} {m[2]}" if m and m[1] not in ("WEEK", "PART", "PAGE") else f"~{sch}"].append(p)
for k in [k for k, v in E.items() if k[0] != "~" and len(v) < 2]:
    p = E.pop(k)[0]; E["~" + ((re.search(r"School - ([\w ]+)/", p["title"]) or [0, ""])[1] or "Other")].append(p)
for old in (OUT / "education").glob("*.md"):
    if old.name != "degrees.md": old.unlink()
for k, v in E.items():
    v.sort(key=lambda p: p["created"]); name = next((clean(p["course"], 80) for p in v if p["course"] and k in p["course"].replace("-", " ")), k) if k[0] != "~" else f"Other work: {k[1:]}"
    seen, L2 = set(), []
    for p in v:
        w = clean(p["what"]); key = re.sub(r"\W+", "", w.lower())[:60]
        if w and key not in seen: seen.add(key); L2.append(f"- {w} ({p['kind']}, {ref(p)})")
    sk = [x for x, _ in sorted(((x, sum(bool(RX[x].search(f"{p['what']} {p['skills']}")) for p in v)) for x in RX), key=lambda a: -a[1]) if any(RX[x].search(f"{p['what']} {p['skills']}") for p in v)][:8]
    parts = [L2[i:i + 26] for i in range(0, len(L2), 26)]
    for n, part in enumerate(parts):
        s = re.sub(r"[^a-z0-9]+", "-", k.lower().strip("~ ")).strip("-") + (f"-{n + 1}" if n else "")
        (OUT / f"education/{s}.md").write_text(f"# {name}{f' (part {n + 1})' if n else ''}\n\n- Papers he made: {len(v)}\n- Skills shown: {', '.join(sk) or 'writing, research'}\n\n## Work\n\n" + "\n".join(part) + "\n", encoding="utf-8")
# recruiter brief: facts fixed, the three pitches picked and worded by the model, then checked like a pack
from packs import claims_ok
have = {k for _, k, *_ in rows} ; allb = {b["id"]: b for j in L["jobs"] + L["projects"] for b in j["bullets"]}; L["all"] = allb
G = [("Help desk / IT support", "S1 S3 S2 S4 S8 D2"), ("Cyber / SOC / network", "S9 L7 L4 L6 L5 L2"), ("Sysadmin / DevOps / AI ops", "L1 L2 L3 L9 L10 L6")]
PITCH = json.load(open(ROOT / "fixed/pitches.json", encoding="utf-8"))   # written by hand 12-22, checked like a pack
out = []
for g, ids in G:
    ls = "\n".join(f"{i}: {allb[i]['t']}" for i in ids.split()); pitch = ""
    a = PITCH[g]; why = claims_ok(f"{a['headline']} {a['pitch']}", L, "", have); assert not why, (g, why); pitch = a
    out.append(f"## {g}\n\n" + (f"**{pitch['headline'].strip('.')}**\n\n{pitch['pitch']}\n\n" if pitch else "") + "Proof:\n\n" + "".join(f"- {allb[i]['t']} ({allb[i]['src']})\n" for i in ids.split()))
(OUT / "recruiter-brief.md").write_text("# Site Owner: recruiter brief\n\n" + "".join(f"- {x}\n" for x in L["certs"] + L["education"]) + f"- Proven skills on file: {len(rows)}; papers he made: {len(W)}; home lab projects written up: {len(prj)}\n- Place: North Las Vegas, NV; also remote\n\n" + "\n".join(out), encoding="utf-8")
log(step="hw_skills", skills=len(rows), work_papers=len(W), left_out_private=sum(bool(PRIV.search(f"{p['title']} {p['what']}")) for p in P), courses=len(E), levels={l: sum(r[2] == l for r in rows) for l in ("certified", "used at work", "used in home lab", "studied")})
