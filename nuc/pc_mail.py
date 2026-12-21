#!/usr/bin/env python3
"""pc_mail.py SUBJECT < body - send Jason one email from the PC's jobs, with their own subject (2026-12-07).

The PC's Tuesday maintenance (D:/scratchpad/tools/os_update/pc_maintenance.ps1) pipes its report here over ssh:
"Hello from the PC: maintenance went well" or "... needs a look". nuc_alert_mail.py is for failure notes and always
says "<host>: <note> needs a look"; this sends the subject given. Same Gmail account and app password item as
weekly_updates.py (read from Proton Pass at send time, never printed). Subject: one line, max 120 characters.
Exit 0 = sent, 1 = bad input, 2 = send failed.
"""
import smtplib
import sys
from email.message import EmailMessage

from weekly_updates import GMAIL, gmail_app_password

if len(sys.argv) != 2 or not sys.argv[1].strip() or "\n" in sys.argv[1] or len(sys.argv[1]) > 120:
    print("usage: pc_mail.py 'one-line subject' < body", file=sys.stderr)
    sys.exit(1)
body = sys.stdin.read()[:20000]
if not body.strip():
    print("empty body", file=sys.stderr)
    sys.exit(1)
msg = EmailMessage()
msg["Subject"] = sys.argv[1].strip()
msg["From"] = f"Homelab <{GMAIL}>"
msg["To"] = GMAIL
msg.set_content(body)
try:
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(GMAIL, gmail_app_password())
        s.send_message(msg)
except (OSError, smtplib.SMTPException) as e:
    print(f"send failed: {type(e).__name__}", file=sys.stderr)
    sys.exit(2)
print("sent")
