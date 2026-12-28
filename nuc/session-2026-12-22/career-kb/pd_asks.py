#!/usr/bin/env python3
"""pd_asks.py (12-22, NUC cron every 2 min): jobs pasted on the My jobs card -> a job file + resume and letter, then back
on the card. Pasted text is data only. Quiet when nothing waits. Never applies to anything."""
import datetime as dt, json, os, re, subprocess, sys
from pathlib import Path
import jobs_lib as J
H = Path.home(); PI = ["ssh", "-p", "850", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ControlMaster=auto", "-o", "ControlPath=/tmp/pd-asks-%C", "-o", "ControlPersist=90", "jason@100.64.0.16"]
if len(sys.argv) < 2:   # cron starts this each minute: look every 2 seconds, so a shared link is ready in seconds
    import time
    end = time.time() + 57
    while time.time() < end:
        if subprocess.run(PI + ["ls ~/print-files/jobs/asks/*.json >/dev/null 2>&1"], timeout=40).returncode == 0: subprocess.run([sys.executable, __file__, "now"], timeout=280)
        time.sleep(2)
    sys.exit(0)
r = subprocess.run(PI + ["cd ~/print-files/jobs/asks 2>/dev/null && for f in *.json; do [ -f \"$f\" ] && { echo \"@@$f\"; cat \"$f\"; echo; }; done; true"], capture_output=True, text=True, timeout=60)
if r.returncode or "@@" not in r.stdout: sys.exit(0)
done, seen_co = [], []
for part in r.stdout.split("@@")[1:]:
    name, _, body = part.partition("\n")
    if not re.fullmatch(r"\d+-(jason|mom)\.json", name): continue
    try: a = json.loads(body)
    except ValueError: a = None
    done.append(name)
    if not a or a.get("who") not in ("jason", "mom"): continue
    seen_co.append(a["company"]); who = a["who"]; kb = H / ("career-kb" if who == "jason" else "career-kb-mom"); pay = (re.search(r"\$ ?\d[\d,.]*(?: ?(?:-|–|to) ?\$ ?\d[\d,.]*)?(?: ?(?:an?|per|/) ?(?:hour|hr|year))?", a["text"]) or [""])[0]
    d = {"title": a["title"], "company": a["company"], "place": "see posting", "pay": pay, "posted": dt.date.today().isoformat(), "source": "Pasted", "apply": a.get("link") or "", "text": a["text"], "group": (J.group(a["title"]) or "helpdesk") if who == "jason" else "general"}
    if not J.safe_header(d): print(json.dumps({"ask": "refused header", "who": who})); continue
    n = J.filename(d); md = re.sub(r"^- Status: blocked$", "- Status: new", J.md(d), count=1, flags=re.M); (kb / "jobs" / n).write_text(md, encoding="utf-8")
    x = subprocess.run([sys.executable, str(H / "career-kb-tools/packs.py"), "make", "--who", who, "--job", n], env={**os.environ, "KB_WHO": who}, capture_output=True, text=True, timeout=300); print(x.stdout.strip()[-300:], x.stderr[-200:])
subprocess.run([sys.executable, str(H / "career-kb-tools/pd_jobs_sync.py")], timeout=180)   # papers first, so the person is not kept waiting
import company_check as K
new = 0
for c in dict.fromkeys(seen_co):
    try: new += bool(K.line(K.check(c)))
    except (OSError, ValueError, subprocess.SubprocessError): pass
if new: subprocess.run([sys.executable, str(H / "career-kb-tools/pd_jobs_sync.py")], timeout=180)
subprocess.run(PI + ["cd ~/print-files/jobs/asks && mkdir -p done && mv -- " + " ".join(done) + " done/"], timeout=60)
