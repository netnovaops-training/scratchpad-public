"""job_match.py (12-22, Jason: "find onet and other skills ... technologies often worked with on an enterprise network ... save it to help with newer resume building"): O*NET 31.1 -> guides/.
onet-<kind>.md  core tasks + skills for the kinds of job he looks for (food, delivery, stock, cashier, service, store lead, network).
network-tech.md  the software employers name for network, server, support and security work: marked In demand / Hot by O*NET, sorted by what he has proven, studied, or not touched.
did-you-do-this.md  O*NET tasks for jobs he really had, as yes/no questions. A task is what the JOB usually is, never proof that he did it: only his yes, or a paper, puts a line on a resume.
Includes information from the O*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under CC BY 4.0."""
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
D = Path("../onet"); R = lambda n: list(csv.DictReader(open(D / n, encoding="utf-8-sig")))   # noqa: E731
OUT = Path(sys.argv[1]) / "guides"; OUT.mkdir(parents=True, exist_ok=True)
NOTE = "\nIncludes information from the O*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under CC BY 4.0. Changed: shortened and sorted.\n"
occ = {r["O*NET-SOC Code"]: r["Title"] for r in R("occupation_data.csv")}; T = defaultdict(list); S = defaultdict(list)
for r in R("task_statements.csv"):
    if r["Task Type"] == "Core": T[r["O*NET-SOC Code"]].append(r["Task"])
for f in ("essential_skills.csv", "transferable_skills.csv"):
    for r in R(f):
        if r["Scale ID"] == "IM": S[r["O*NET-SOC Code"]].append((float(r["Data Value"]), r["Element Name"]))
KINDS = {"fast-food-worker": "35-3023.00", "fast-food-cook": "35-2011.00", "food-shift-lead": "35-1012.00", "delivery-driver": "53-3031.00", "stocker": "53-7065.00", "cashier": "41-2011.00", "customer-service": "43-4051.00", "store-lead": "41-1011.00", "network-support": "15-1231.00", "network-architect": "15-1241.00"}
for k, c in KINDS.items():
    assert T[c], k
    (OUT / f"onet-{k}.md").write_text(f"# What this job does: {occ[c]}\n\nO*NET code {c}: https://www.onetonline.org/link/summary/{c}\n\nUse these words only for things Jason has really done.\n\n## Core tasks\n\n" + "".join(f"- {t}\n" for t in T[c][:14]) + "\n## Skills employers rate highest\n\n" + "".join(f"- {n}\n" for _, n in sorted(S[c], reverse=True)[:8]) + NOTE, encoding="utf-8", newline="\n")
# --- enterprise network technology
IT = {"15-1244.00": "server and network admin", "15-1231.00": "network support", "15-1241.00": "network design", "15-1232.00": "user support", "15-1212.00": "security"}
W = defaultdict(lambda: {"occ": set(), "demand": 0, "hot": False, "cat": ""})
for r in R("software_skills.csv"):
    if r["O*NET-SOC Code"] in IT: x = W[r["Workplace Example"]]; x["occ"].add(IT[r["O*NET-SOC Code"]]); x["demand"] += r["In Demand"] == "Y"; x["hot"] |= r["Hot Technology"] == "Y"; x["cat"] = r["Element Name"]
L = json.loads(Path("data/library.json").read_text(encoding="utf-8")); proven = " ".join(b["t"] for j in L["jobs"] + L["projects"] for b in j["bullets"]) + " " + json.dumps(L["skills"]); studied = json.dumps(L.get("coursework", {})) + json.dumps(L["education"])
for l in open("data/papers.jsonl", encoding="utf-8"):
    r = json.loads(l)
    if r.get("jason_made"): studied += f" {r.get('what')} {r.get('course')} {' '.join(map(str, r.get('skills') or []))}"
ALIAS = {"Microsoft Access": "microsoft access", "Apple macOS": "mac ?os|apple and mobile", "Apple iOS": r"\bios\b|apple and mobile", "Git": r"\bgit\b", "Microsoft Active Directory": "active directory", "Microsoft Windows Server": "windows server", "Microsoft PowerShell": "powershell", "Microsoft Office software": "office 365|microsoft 365|microsoft office", "Microsoft Windows": r"windows (?:10|11|desktop)", "Amazon Web Services AWS software": r"\baws\b|ec2", "Amazon Web Services AWS CloudFormation": "cloudformation", "Structured query language SQL": r"\bsql\b", "Border Gateway Protocol BGP": r"\bbgp\b", "Microsoft Azure software": "azure", "Docker": "docker", "Linux": "linux", "Bash": r"\bbash\b", "Cisco": "cisco"}
def has(n, text):
    rx = ALIAS.get(n) or re.escape(re.sub(r"\b(?:software|system|Microsoft|The|Apache)\b", "", n).strip()); return len(rx) > 1 and re.search(rf"(?<!\w)(?:{rx})(?!\w)", text, re.I)
rows = sorted(W.items(), key=lambda x: (-x[1]["demand"], -len(x[1]["occ"]), x[0])); top = [(n, x) for n, x in rows if x["demand"] or (x["hot"] and len(x["occ"]) >= 3)]
G = {"On his resume now (some are class or home labs, and his resume says so)": [], "Studied: in his course papers, not used at work yet": [], "Not on file: learn or show one": []}
for n, x in top: G[list(G)[0 if has(n, proven) else 1 if has(n, studied) else 2]].append(f"- {n} ({x['cat'].replace(' software', '')}{'; in demand for ' + str(x['demand']) + ' of 5 job kinds' if x['demand'] else ''})")
o = "# Technology on enterprise networks\n\nWhat employers name in job ads for network, server, support and security work (O*NET In Demand and Hot Technology lists). Only the first group may go on a resume.\n"
for h, v in G.items(): o += f"\n## {h}\n\n" + "\n".join(v[:26]) + "\n"
(OUT / "network-tech.md").write_text(o + NOTE, encoding="utf-8", newline="\n")
# --- his own jobs as yes/no questions
MINE = {"Burger King kitchen and counter": ("35-2011.00", "35-3023.00"), "Burger King team leader": ("35-1012.00",), "Domino's delivery and ovens": ("53-3031.00", "35-2011.00"), "AOC Texaco cashier": ("41-2011.00",)}
o = "# Did you do this?\n\nCommon tasks for jobs Jason really had. A yes from him turns a task into a resume line. Until then nothing here is used.\n"
seen = set()
for h, cs in MINE.items():
    o += f"\n## {h}\n\n"
    for t in [t for c in cs for t in T[c]]:
        if t in seen or re.search(r"liquor|wine|vending|frozen-custard|medical supplies|garbage", t) or o.count("\n- ", o.rfind("## ")) >= 11: continue
        seen.add(t); o += f"- [ ] {t}\n"
(OUT / "did-you-do-this.md").write_text(o + NOTE, encoding="utf-8", newline="\n")
print({h: len(v) for h, v in G.items()}); print({p.name: p.stat().st_size for p in OUT.glob("*.md")})
