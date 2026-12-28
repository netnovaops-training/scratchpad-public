#!/usr/bin/env python3
"""12-21 (Jason: "moms at 5:25 pm"): cron sends each ~/.secrets/pd-later/<who>.eml once, then deletes it.
A later run finds nothing and does nothing. Log: ~/pd-alerts.log (subject + result only, never the body)."""
import smtplib
import sys
import time
from email import message_from_bytes, policy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

for f in sorted((Path.home() / ".secrets/pd-later").glob("*.eml")):
    m = message_from_bytes(f.read_bytes(), policy=policy.default)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
        s.starttls(); s.login(FROM, app_password()); s.send_message(m)
    f.unlink()
    print(time.strftime("%F %T"), "pd_send_later sent:", m["Subject"])
