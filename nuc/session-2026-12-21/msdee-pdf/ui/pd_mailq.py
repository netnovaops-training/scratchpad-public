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
FAMILY = {"user5@example.com", "user1@example.com", "user3@example.com", "user4@example.com"}   # 12-21: Print Dammit users
NAMES = {"user5@example.com": "Mom"}


def call(path, body=None):
    req = urllib.request.Request(PAT + path, headers={**H, "Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    dry = "--dry-run" in sys.argv
    age = int(__import__("os").environ.get("PD_MIN_AGE", "0"))   # 12-21: NUC = backup (600), msdee = first (0)
    todo = [x for x in json.loads(call("/api/mailq")) if x.get("at", 0) < __import__("time").time() - age]
    if not todo:
        return
    pw = None
    for x in todo:
        if not dry:   # 12-21: the other sender (NUC or Mom's Pi) may have it already
            try:
                call("/api/mailq/claim", {"id": x["id"], "to": x["to"]})
            except Exception:  # noqa: BLE001  409 = taken, or busy: next run
                continue
        if x.get("kind") == "linkask":   # 12-21: someone asks for a link; Jason approves (or not)
            if dry:
                print("would ask Jason about a", x.get("dev"), "link for", x.get("from"))
                continue
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = f"{x['from']} asks for a Print Dammit link ({x['name']})", FROM, x["to"]
            msg.set_content(f"{x['from']} asked for a new Print Dammit link for "
                            f"{'an Android phone' if x.get('dev') == 'android' else 'a computer'}.\n\n"
                            f"To say OK, open this (you must be signed in on your own device):\n"
                            f"https://msdee.example.com/approve/{x['id']}\n\nDidn't expect this? Ignore it; nothing is made.\n")
            pw = pw or app_password()
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
                s.starttls()
                s.login(FROM, pw)
                s.send_message(msg)
            call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
            print(f"{time.strftime('%F %R')} asked Jason about a {x.get('dev')} link for {x.get('from')}")
            continue
        if x.get("kind") == "link":   # 12-21: "email me my link"; the link is made now and only lives in this email
            if dry:
                print("would send a", x.get("dev"), "link to", NAMES.get(x["to"], "Jason"))
                continue
            try:
                r = json.loads(call("/api/mailq/link", {"id": x["id"]}))
            except Exception as e:  # noqa: BLE001  one bad request must not block the rest of the queue
                print(f"{time.strftime('%F %R')} link {x['id']}: {type(e).__name__}")
                call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
                continue
            dev = "Android phone" if r.get("dev") == "android" else "computer"
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = f"Your Print Dammit link for your {dev}", FROM, x["to"]
            msg.set_content(f"Here is your Print Dammit link for your {dev}.\n\nOpen it on that {dev} and you are in. "
                            f"No password:\n\n{r['link']}\n\nIt keeps working. Keep this email: if the {dev} ever "
                            "forgets you, open the link again.\n\nDidn't ask for this? Just ignore it. Only you got it.\n")
            pw = pw or app_password()
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
                s.starttls()
                s.login(FROM, pw)
                s.send_message(msg)
            call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
            print(f"{time.strftime('%F %R')} sent a {x.get('dev')} link to {NAMES.get(x['to'], 'Jason')}")
            continue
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
            if x.get("reply"):   # 12-21: sent to someone outside the family; their reply goes to the sender
                msg["Reply-To"] = x["reply"]
            if x["to"] not in FAMILY:   # 12-21: someone outside the family: no site link, reply goes back
                msg.set_content(f"{x['from']} sent you \"{x['name']}\". It is attached to this email as a PDF.\n\n"
                                + (f"To answer {x['from']}, just reply to this email.\n" if x.get("reply") else ""))
            else:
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
