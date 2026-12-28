#!/usr/bin/env python3
"""12-21: read the 6 device links back out of the 3 Print Dammit drafts (so a redo keeps the same links).
Writes who<TAB>android|pc<TAB>link lines to stdout for pd_drafts3.py; never meant to be shown on a screen."""
import email
import imaplib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

WHO = {"Print Dammit: your links, Mom": "mom", "Your Print Dammit links, Zanetta": "casey", "Your Print Dammit links, Jason": "jason"}
im = imaplib.IMAP4_SSL("imap.gmail.com"); im.login(FROM, app_password()); im.select('"[Gmail]/Drafts"', readonly=True)
n = 0
for num in im.search(None, "SUBJECT", '"Print Dammit"')[1][0].split():
    m = email.message_from_bytes(im.fetch(num, "(RFC822)")[1][0][1])
    who = WHO.get(m["Subject"])
    body = next((p.get_payload(decode=True).decode() for p in m.walk() if p.get_content_type() == "text/plain"), "")
    for kind, tok in re.findall(r"(Android|PC) link.*?\n\s*(https://msdee\.example\.com/d/\S+)", body):
        if who:
            print(f"{who}\t{kind.lower()}\t{tok}"); n += 1
im.logout()
print(f"links read: {n}", file=sys.stderr)
