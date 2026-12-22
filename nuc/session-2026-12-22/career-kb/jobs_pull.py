#!/usr/bin/env python3
"""jobs_pull.py (12-22): NUC cron, daily. Free public job feeds (Remotive, RemoteOK, Jobicy; no key, no login, no
personal data sent) -> jobs/*.md for Jason's groups. Each feed asks for a link back: Source + Apply keep it.
A feed that is down is skipped and named; yesterday's jobs stay. Old unapplied jobs (45 days) move to jobs/old/."""
import datetime as dt, json, re, sys, urllib.request
from pathlib import Path
import jobs_lib as J
KB = Path(sys.argv[1]); (KB / "jobs/old").mkdir(parents=True, exist_ok=True)
US = re.compile(r"\b(usa?|united states|north america|americas|worldwide|anywhere|remote)\b|^$", re.I)
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (job feed reader)"}), timeout=40) as r:
        return json.loads(r.read(20_000_000))   # a cut-off body is bad JSON: that feed is skipped
def remotive():
    for c in ("devops", "all-others", "customer-service", "software-dev"):
        for x in get(f"https://remotive.com/api/remote-jobs?category={c}&limit=100").get("jobs", []):
            yield x["title"], x["company_name"], x.get("candidate_required_location", ""), x.get("salary", ""), x["publication_date"][:10], x["url"], x["description"]
def remoteok():
    for x in get("https://remoteok.com/api")[1:]:
        lo, hi = x.get("salary_min") or 0, x.get("salary_max") or 0
        yield x.get("position", ""), x.get("company", ""), x.get("location", ""), f"${lo:,} - ${hi:,} a year" if hi else "", x.get("date", "")[:10], x.get("url", ""), x.get("description", "")
def jobicy():
    for ind in ("admin-support", "technical-support", "dev", "engineering"):
        for x in get(f"https://jobicy.com/api/v2/remote-jobs?count=50&geo=usa&industry={ind}").get("jobs", []):
            yield x["jobTitle"], x["companyName"], x.get("jobGeo", ""), "", x["pubDate"][:10], x["url"], x["jobDescription"]
new, seen, down = 0, 0, {}
have = {p.name.rsplit("-", 1)[-1] for p in KB.glob("jobs/**/*.md")}
cut = (dt.date.today() - dt.timedelta(days=30)).isoformat()
for name, feed in (("Remotive", remotive), ("RemoteOK", remoteok), ("Jobicy", jobicy)):
    try:
        for title, co, place, pay, posted, url, text in feed():
            seen += 1; g = J.group(title)
            if not g or J.NOT.search(title) or J.SENIOR.search(title) or not US.search(place or "") or posted < cut or not url.startswith("https://"):
                continue
            d = {"title": J.plain(title)[:120], "company": J.plain(co)[:60], "place": "Remote" + (f" ({place[:40]})" if place else ""), "pay": pay, "posted": posted,
                 "source": name, "apply": url, "text": text, "group": g}
            n = J.filename(d)
            if n.rsplit("-", 1)[-1] not in have and J.safe_header(d):
                (KB / "jobs" / n).write_text(J.md(d), encoding="utf-8"); have.add(n.rsplit("-", 1)[-1]); new += 1
    except Exception as e:  # noqa: BLE001  one feed down must not stop the others
        down[name] = type(e).__name__
old = 0; lim = (dt.date.today() - dt.timedelta(days=45)).isoformat()
for p in KB.glob("jobs/*.md"):
    t = p.read_text(encoding="utf-8"); f = dict(re.findall(r"^- (Status|Posted|Source): *(.*)$", t.partition("## Posting")[0], re.M))
    if f.get("Source") != "Indeed" and f.get("Status") in ("new", "blocked") and f.get("Posted", "9") < lim:
        p.rename(KB / "jobs/old" / p.name); old += 1
print(json.dumps({"step": "jobs_pull", "seen": seen, "new": new, "aged_out": old, "down": down}))
