#!/usr/bin/env python3
"""12-21 AFK: put the welcome emails for Zanetta and Mom into Jason's Gmail DRAFTS (IMAP APPEND, same app password as
pd_printer_alerts). Zanetta's two device links come in on stdin (tab-separated name, link) and go only into her draft.
Jason rewrites both once the how-to PDF + video exist ([HOW-TO PDF] / [VIDEO] placeholders), then sends them himself."""
import imaplib
import sys
import time
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

links = [l.rstrip("\n").split("\t") for l in sys.stdin if "\t" in l]
assert len(links) == 2 and all(u.startswith("https://msdee.example.com/d/") for _, u in links), "need 2 links"
Z = f"""Hi Zanetta,

This is Print Dammit, the family's own printing and paperwork page (Mom's printer is in Las Vegas). It's free for you to
use, from anywhere in the world:

- Send paperwork here: it is saved in your own "Z" folder, and Mom and Jason see it too. You choose: print it right
  away at Mom's (it prints in real time) or just save it.
- Look things up: you can search Mom's and Jason's papers too, so you can help out when something is needed.
- Ask for a scan: ask for a paper or a folder and we can scan it and send it to you right away.
- Share: send any paper to Mom or Jason (tick who), or to your own apps.

Your private links (one per device; open each ON that device once, then it stays signed in, no password):
"""
for name, url in links:
    Z += f"  {name}:  {url}\n"
Z += """
Then install it so it opens like an app: Android: menu (3 dots) > Install app. PC (Chrome/Edge): the install icon in
the address bar. If you ever clear your cookies or use private browsing, just open your link again.

How to use it, step by step:
  Guide (PDF): [HOW-TO PDF]
  Video walkthrough: [VIDEO]

Good to know: this runs on a free web address, so some networks or VPNs may block it. If it doesn't load, turn your
VPN off and try again. (If it's ever needed, we can move it to a paid address.) Sending costs you nothing.

Keep these links private, like a key. If a phone is lost, tell Jason and he switches that link off.

Love,
Jason
"""
M = """Hi Mom,

Print Dammit no longer has a sign-in page. You have two private links, one for your phone and one for your computer.
Tap each one ON that device, once. It opens right into Print Dammit and stays that way.

  Your phone:     [paste "Mom (Android phone)" link from the 'your 4 device links' email]
  Your computer:  [paste "Mom (PC)" link]

Then put it on your home screen (I'll walk you through it).

What it does for you, and how, step by step with pictures and a slow video:
  Guide (PDF): [HOW-TO PDF]
  Video: [VIDEO]

Love you,
Jason
"""
im = imaplib.IMAP4_SSL("imap.gmail.com")
im.login(FROM, app_password())
box = next((l.decode().split(' "/" ')[-1] for l in im.list()[1] if b"\\Drafts" in l), '"[Gmail]/Drafts"')
for subj, body in (("Your Print Dammit links (Zanetta) - DRAFT, add PDF + video", Z),
                   ("Print Dammit: your links, Mom - DRAFT, add PDF + video", M)):
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = subj, FROM, ""
    m.set_content(body)
    im.append(box, "\\Draft", imaplib.Time2Internaldate(time.time()), m.as_bytes())
im.logout()
print("2 drafts saved in", box)
