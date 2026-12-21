#!/usr/bin/env python3
"""cron_log_check.py - weekly check of the cron logs (2026-12-09, ticket 477 P2-SEC-nine-cron-lines-send-output-dev).
Cron jobs used to send their output to /dev/null, so three broken jobs went unnoticed. Now each writes
~/logs/cron-<job>.log; this scans the last 7 days of those logs for "No such file", "Traceback", "FAIL",
"Error"/"error:" lines, mails Jason a short list when there are any (Gmail sender from weekly_email.py, password from
Proton Pass, never printed), and trims any log over 2 MB to its last 1 MB. Usage: cron_log_check.py [--dry]"""
import pathlib, re, sys, time
from email.message import EmailMessage
LOGS = pathlib.Path.home() / "logs"
PAT = re.compile(r"No such file|Traceback|FAIL|\bError\b|error:", re.I)
hits = {}
for p in sorted(LOGS.glob("cron-*.log")):
    if p.name == "cron-log-check.log" or time.time() - p.stat().st_mtime > 7 * 86400:
        continue
    if p.stat().st_size > 2_000_000:   # keep the logs small
        data = p.read_bytes()[-1_000_000:]
        p.write_bytes(data[data.find(b"\n") + 1:])
    lines = [l for l in p.read_text(errors="replace").splitlines()[-2000:] if PAT.search(l)]
    if lines:
        hits[p.name] = lines
stamp = time.strftime("%F %T")
if not hits:
    print(stamp, "cron logs clean"); sys.exit(0)
text = "\n\n".join(f"{n}: {len(l)} line(s), last ones:\n" + "\n".join(x[:300] for x in l[-5:]) for n, l in hits.items())
if "--dry" in sys.argv:
    print(text); sys.exit(0)
sys.path.insert(0, str(pathlib.Path.home() / "learning-src"))
import smtplib, weekly_email as w  # noqa: E402
msg = EmailMessage()
msg["Subject"], msg["From"], msg["To"] = f"Cron errors this week: {len(hits)} job(s)", w.GMAIL, w.TO_JASON
msg.set_content("Cron job errors found in ~/logs on the NUC (weekly check, ticket 477):\n\n" + text)
with smtplib.SMTP("smtp.gmail.com", 587, timeout=120) as s:
    s.starttls(); s.login(w.GMAIL, w.gmail_app_password()); s.send_message(msg)
print(stamp, "mailed", len(hits), "job(s):", ", ".join(hits))
