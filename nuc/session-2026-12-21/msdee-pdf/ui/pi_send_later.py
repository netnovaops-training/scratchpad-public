#!/usr/bin/env python3
"""pi_send_later.py (12-21, Jason: "hold mom's email til Christmas", "the pi is far cheaper to power"): msdee cron
sends each ~/.secrets/pd-later/<who>.eml once, then deletes it. Gmail app password + sender come from the same 600
files pi_mailq.py uses (never printed). Log ~/pi-mailq.log: subject + result only, never the body."""
import smtplib
import sys
import time
from email import message_from_bytes, policy
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROM = (HERE / "mail-from.txt").read_text().strip()
pw = "".join(c for c in (HERE / "gmail-app.secret").read_text() if c.isalnum())
if len(pw) != 16:
    sys.exit("No usable Gmail app password on this Pi; nothing sent.")
for f in sorted((Path.home() / ".secrets/pd-later").glob("*.eml")):
    m = message_from_bytes(f.read_bytes(), policy=policy.default)
    if "--dry-run" in sys.argv:
        print("would send:", m["Subject"], "to", m["To"]); continue
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
        s.starttls(); s.login(FROM, pw); s.send_message(m)
    f.unlink()
    print(time.strftime("%F %T"), "pi_send_later sent:", m["Subject"])
