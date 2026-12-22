"""onet_guides.py (12-22): O*NET 31.1 core tasks + top skills per job kind -> guides/onet-<kind>.md, so a resume can use the words employers expect. Tasks are what the JOB does, never proof that a person did it."""
import csv, sys
from collections import defaultdict
from pathlib import Path
D = Path("../onet"); R = lambda n: list(csv.DictReader(open(D / n, encoding="utf-8-sig")))  # noqa: E731
occ = {r["O*NET-SOC Code"]: r["Title"] for r in R("occupation_data.csv")}; T = defaultdict(list)
for r in R("task_statements.csv"):
    if r["Task Type"] == "Core": T[r["O*NET-SOC Code"]].append(r["Task"])
S = defaultdict(list); E = R("essential_skills.csv"); nm = next(k for k in E[0] if k in ("Element Name", "Essential Skill", "Skill"))
for r in E:
    if r.get("Scale ID", "IM") == "IM": S[r["O*NET-SOC Code"]].append((float(r["Data Value"]), r[nm]))
K = {"jason": {"help-desk": "15-1232.00", "security-analyst": "15-1212.00", "sysadmin": "15-1244.00", "av-technician": "27-4011.00", "cabling-technician": "49-2022.00", "retail-sales": "41-2031.00"},
     "mom": {"childcare": "39-9011.00", "school-bus-driver": "53-3051.00", "shuttle-driver": "53-3053.00", "cook": "35-2012.00", "office-admin": "43-6014.00", "medical-records": "29-2072.00"}}
for w, m in K.items():
    for k, c in m.items():
        if c not in occ or not T[c]: print("missing", k, c); continue
        Path(f"out/{w}/guides/onet-{k}.md").write_text(f"# What this job does: {occ[c]}\n\nO*NET code {c}: https://www.onetonline.org/link/summary/{c}\n\nUse these words only for things the person has really done.\n\n## Core tasks\n\n" + "".join(f"- {t}\n" for t in T[c][:14])
            + "\n## Skills employers rate highest\n\n" + "".join(f"- {n}\n" for _, n in sorted(S[c], reverse=True)[:8]) + "\nIncludes information from the O*NET 31.1 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET is a trademark of USDOL/ETA.\n", encoding="utf-8"); print(w, k, occ[c], len(T[c]))
