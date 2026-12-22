#!/usr/bin/env python3
"""pd_mailq.py (2026-12-21, plan G3): send the scans Mom (or Jason) asked to "Email it to me" on Print Dammit.
NUC cron every 2 min. Reads msdee GET /api/mailq as Jason (the NUC is the only address msdee trusts), downloads each
PDF, emails it to the address of the person who pressed the button (msdee fills that in, never typed), then marks it
sent. Gmail app password from Pass via pd_printer_alerts.app_password() (never printed). Skips files over 20 MB.
Usage: pd_mailq.py [--dry-run]
"""
import json
import smtplib
import sys
import time
import urllib.request
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import PAT, FROM, app_password  # noqa: E402

H = {"X-Auth-Email": "user1@example.com", "X-Requested-With": "printdammit", "User-Agent": "pd-mailq"}
NAMES = {"user5@example.com": "Mom"}


def call(path, body=None):
    req = urllib.request.Request(PAT + path, headers={**H, "Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    dry = "--dry-run" in sys.argv
    todo = json.loads(call("/api/mailq"))
    if not todo:
        return
    pw = None
    for x in todo:
        pdf = call(f"/api/paper/{x['id']}.pdf" if x.get("kind") == "paper" else f"/api/file/{x['id']}")
        if len(pdf) > 20 * 1024 * 1024 or not pdf.startswith(b"%PDF"):
            print(f"{time.strftime('%F %R')} skip {x['id']}: not a PDF or too big")
            call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
            continue
        if dry:
            print("would send", x["id"], len(pdf), "bytes to", NAMES.get(x["to"], "Jason"))
            continue
        msg = EmailMessage()
        if x.get("from"):   # 12-21: someone shared it with them (checkbox share)
            msg["Subject"], msg["From"], msg["To"] = f"{x['from']} shared a paper with you: {x['name']}", FROM, x["to"]
            msg.set_content(f"{x['from']} sent you \"{x['name']}\" on Print Dammit. It is attached, and it is waiting at "
                            "the top of your Print Dammit page under \"Sent to you\".\n\nhttps://msdee.example.com\n")
        else:
            msg["Subject"], msg["From"], msg["To"] = f"Your scan: {x['name']}", FROM, x["to"]
            msg.set_content("Here is the paper you scanned on Print Dammit. It is also saved in your papers.\n\n"
                            "https://msdee.example.com\n")
        msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=f"{x['name']}.pdf".replace("/", "-"))
        pw = pw or app_password()
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
            s.starttls()
            s.login(FROM, pw)
            s.send_message(msg)
        call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
        print(f"{time.strftime('%F %R')} sent scan {x['id']} to {NAMES.get(x['to'], 'Jason')}")


if __name__ == "__main__":
    main()
