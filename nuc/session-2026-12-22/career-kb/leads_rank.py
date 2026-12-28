"""leads_rank.py WHO RAW.json... HEADERS.db... -> leads-WHO.json (12-22): job alerts from the inbox, best first. Keeps Nevada and remote jobs that fit,
drops senior titles, jobs already applied for (application mails) and jobs that already have a pack."""
import json, os, re, sqlite3, sys
from pathlib import Path
who = sys.argv[1]; os.environ["KB_WHO"] = who
import jobs_lib as J
raw, dbs = [a for a in sys.argv[2:] if a.endswith(".json")], [a for a in sys.argv[2:] if a.endswith(".db")]
FIT = {"jason": r"\b(soc|security|cyber|help ?desk|service desk|support|desktop|it tech|technician|network|systems?|sysadmin|audio|a/?v\b|noc|linux|information tech|infrastructure|sales rep)",
       "mom": r"driver|courier|shuttle|transport|child|preschool|teacher|cook|kitchen|food|office|admin|recept|front desk|supervisor|warehouse|scheduler|patient|medical|records|billing|coding|caregiver|dispatch"}[who]
BAD = {"jason": r"electric|hvac|maintenance tech|pharmacy|nurs|veterinar|automotive|diesel|property|driver|slot tech|surg|dental|insurance agent|guard|officer", "mom": r"\bcdl|owner.operator|\brn\b|\blpn|registered nurse|physician|nurse|software|engineer|attorney|electrician|\bdirector|surg|\bvp\b|van required|1099"}[who]
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", re.sub(r"\(.*?\)|- .*$", "", (s or "").lower())).strip()  # noqa: E731
applied = {}
for d in dbs:
    for day, s in sqlite3.connect(f"file:{d}?mode=ro", uri=True).execute("select substr(date,1,10), subject from headers where subject like 'Indeed Application:%' or subject like '%applying%' or subject like '%your application to%'"):
        m = re.search(r"Indeed Application: (.+)|appl(?:ying|ication) (?:to|at|with|for) (.+)", re.sub(r"\s+", " ", s), re.I)
        if m: k = norm(m[1] or m[2]); applied[k] = max(applied.get(k, ""), day)
kb = Path.home() / ("career-kb" if who == "jason" else "career-kb-mom"); have = {re.sub(r"\W", "", p.read_text(encoding="utf-8").splitlines()[0].lower())[:60] for p in kb.glob("jobs/*.md")}
out, seen = [], set()
for f in raw:
    try: L = json.loads(Path(f).read_text(encoding="utf-8"))["leads"]
    except (OSError, ValueError, KeyError): continue
    for x in L:
        t = x["title"]; k = re.sub(r"\W", "", f"{t} {x['company']}".lower())[:60]
        if k in seen or k in have or not re.search(FIT, t, re.I) or re.search(BAD, t, re.I) or J.SENIOR.search(t.replace("Supervisor", "")) or not re.search(r"\bNV\b|remote|las vegas|henderson|nevada", x["place"], re.I) or not re.match(r"https://(?:[\w-]+\.)*(?:indeed|linkedin|ziprecruiter)\.com(?:/|$)", x["link"]) or not J.safe_header({**x, "apply": ""}): continue
        seen.add(k); a = applied.get(norm(t), ""); co = next((d for n, d in applied.items() if len(norm(x["company"])) > 4 and norm(x["company"]) in n), "")
        out.append({"id": J.job_id(x["company"], t, x["place"]), **{n: x[n] for n in ("title", "company", "place", "pay", "link", "date")}, "mid": x.get("mid", ""), "subject": x.get("subject", ""), "applied": co or "", "same_title": a, "score": (3 if re.search(r"\bNV\b|vegas|henderson", x["place"], re.I) else 0) + (2 if x["pay"] else 0) + (3 if re.search(r"soc|security|cyber|help ?desk|service desk|desktop|child|preschool|driver|office|admin|supervis", t, re.I) else 0)})
out.sort(key=lambda x: (-x["score"], x["date"]), reverse=False); out.sort(key=lambda x: x["score"], reverse=True)
p = Path.home() / f"career-kb-tools/leads-{who}.json" if Path.home().joinpath("career-kb-tools").exists() else Path(f"leads-{who}.json"); tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(out[:15], ensure_ascii=False), encoding="utf-8"); tmp.replace(p)
print(json.dumps({"step": "leads", "who": who, "kept": len(out), "applied_known": len(applied)}))
