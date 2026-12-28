"""jobs_indeed.py (12-22): Indeed postings read in a Claude session -> jobs/*.md. Indeed has no timed door for the NUC
(it is a claude.ai connector), so this parses the session log for get_job_details results. Never overwrites a job."""
import json, re, sys, time
from pathlib import Path
import jobs_lib as J
kb, logf = Path(sys.argv[1]), Path(sys.argv[2]); ONLY = re.compile(sys.argv[3]) if len(sys.argv) > 3 else None   # which Job Ids (Mom and Jason are searched in the same session)
found = {}
def walk(x):
    if isinstance(x, str):
        if "**Job Id:** JOBSEARCH" in x and "### " in x:
            try: x = json.loads(x)["result"]
            except (ValueError, KeyError, TypeError): pass
            g = lambda k: (re.search(r"\*\*" + k + r":\*\* *(.*)", x) or [0, ""])[1].strip()
            t = re.search(r"### (.+)", x)
            if t and g("Company") and (not ONLY or ONLY.search(g("Job Id"))):
                body = x.split("**Compensation:**", 1)[-1].split("\n", 1)[-1]
                d = {"title": t[1].strip(), "company": g("Company"), "place": g("Location"), "pay": g("Compensation"), "source": "Indeed",
                     "apply": g("View Job URL"), "text": body}
                try: d["posted"] = time.strftime("%Y-%m-%d", time.strptime(g("Posted on"), "%B %d, %Y"))
                except ValueError: d["posted"] = ""
                d["group"] = J.group(d["title"]) or ("general" if ONLY else "helpdesk"); found[J.filename(d)] = d
    elif isinstance(x, dict): [walk(v) for v in x.values()]
    elif isinstance(x, list): [walk(v) for v in x]
for l in open(logf, encoding="utf-8", errors="replace"):
    if "JOBSEARCH_" in l:
        try: walk(json.loads(l))
        except ValueError: pass
(kb / "jobs").mkdir(parents=True, exist_ok=True); new = 0
for n, d in found.items():
    p = kb / "jobs" / n
    if not p.exists(): p.write_text(J.md(d), encoding="utf-8"); new += 1
print(json.dumps({"found": len(found), "new": new}))
