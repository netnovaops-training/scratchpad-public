#!/usr/bin/env python3
"""12-21: email one fresh device link (stdin, never printed) to Jason. python3 pd_mail_link.py "Android phone" """
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

link = sys.stdin.read().strip()
assert link.startswith("https://msdee.example.com/d/"), "no link"
dev = sys.argv[1] if len(sys.argv) > 1 else "device"
m = EmailMessage()
m["Subject"], m["From"], m["To"] = f"Your new Print Dammit link ({dev})", FROM, FROM
m.set_content(f"""Your new Print Dammit link for your {dev}. Open it ON that device; it opens your page (/jason) and stays signed in.

  {link}

The old one is switched off. Keep this one private.
""")
with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
    s.starttls(); s.login(FROM, app_password()); s.send_message(m)
print("emailed:", m["Subject"])
