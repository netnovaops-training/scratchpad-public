#!/usr/bin/env python3
"""12-21 AFK, Jason: "when the links go into my drafts they are for who they say they are, casey mom and myself with an
android PC for each ... android version and PC version with two separate links ... tell how to install them in the PDF";
"the PDF walkthrough in the email and the video walkthrough as a Google Drive link".

Puts 3 drafts (Mom, Zanetta, Jason) in Jason's Gmail Drafts (IMAP APPEND, same app password as pd_printer_alerts).
Each: that person's Android link + PC link (stdin, never printed), their Drive video link, their how-to PDF attached.
Removes the older Print Dammit welcome drafts (exact subjects below) first, so a re-run leaves one draft per person.
  stdin: who<TAB>android|pc<TAB>https://msdee.example.com/d/...   (6 lines)
  python3 pd_drafts3.py <pdf folder> mom=<drive url> casey=<drive url> jason=<drive url>
Nothing is sent: Jason reads and sends each draft himself."""
import imaplib
import json
import os
import smtplib
import sys
import time
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

PDFS = Path(sys.argv[1])
VIDEO = dict(a.split("=", 1) for a in sys.argv[2:])
SITE = "https://msdee.example.com/d/"
links = {}
for line in sys.stdin:
    p = line.strip().split("\t")
    if len(p) == 3 and p[0] in ("mom", "casey", "jason") and p[1] in ("android", "pc") and p[2].startswith(SITE):
        links[(p[0], p[1])] = p[2]
assert len(links) == 6, f"need 6 links, got {len(links)}"

OLD = ["Your Print Dammit links (Zanetta) - DRAFT, add PDF + video", "Print Dammit: your links, Mom - DRAFT, add PDF + video"]
SUBJ = {"mom": "Print Dammit: your links, Mom", "casey": "Your Print Dammit links, Zanetta", "jason": "Your Print Dammit links, Jason"}
TO = {"mom": "user5@example.com", "casey": "user4@example.com", "jason": FROM}


PAGE = {"mom": ("msdee.example.com", "purple"), "casey": ("msdee.example.com/casey", "pink"),
        "jason": ("msdee.example.com/jason", "red and black")}
HI = {"mom": "Hi Mom,", "casey": "Hi Zanetta,", "jason": "Jason,"}
BYE = {"mom": "Love you,\nJason", "casey": "Love,\nJason", "jason": ""}
EXTRA = {"casey": "It runs on a free web address, so a VPN may block it (turn the VPN off if it won't load). It costs you nothing.\n\n"}


def body(who):
    """Short email (12-21 Jason: "edit the email to be shorter ... the times and where to click"; then "slow it down")."""
    page, col = PAGE[who]
    parts = json.loads((PDFS / f"{who}-parts.json").read_text())
    plist = "\n".join(f"  {t}  {name}" for t, name in parts)
    return f"""{HI[who]}

Here is Print Dammit. Your own page is {page} ({col}). No password: your link is your key.

  📱 Android link (open it ON your phone):
  {links[(who, 'android')]}

  💻 PC link (open it ON your computer, in Chrome or Edge):
  {links[(who, 'pc')]}

Open each once on its own device, then install it as an app (page 1 of the attached guide shows how).

Your guide and your video are waiting on your page. Once your link has opened Print Dammit, tap
"How it works: video + guide" at the top (or go to msdee.example.com/howto). They explain everything about
your page and how it works: a slow video with your own papers, every step written out, and a button for each part.
The same guide is attached here too. Where each part starts in the video:
{plist}

{EXTRA.get(who, "")}Keep your links private. Lost one? Go to msdee.example.com/link.

{BYE[who]}
"""


SEND = set(filter(None, os.environ.get("PD_SEND", "").split(",")))
LATER = set(filter(None, os.environ.get("PD_LATER", "").split(",")))
LATERDIR = Path.home() / ".secrets/pd-later"
done = []
im = imaplib.IMAP4_SSL("imap.gmail.com")
im.login(FROM, app_password())
box = next((l.decode().split(' "/" ')[-1] for l in im.list()[1] if b"\\Drafts" in l), '"[Gmail]/Drafts"')
im.select(box)
gone = 0
for s in OLD + list(SUBJ.values()):
    typ, d = im.search("UTF-8", "SUBJECT", f'"{s}"')
    for n in (d[0].split() if typ == "OK" and d and d[0] else []):
        im.store(n, "+FLAGS", "\\Deleted"); gone += 1
im.expunge()
for who in ("mom", "casey", "jason"):
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = SUBJ[who], FROM, TO[who]
    m.set_content(body(who))
    pdf = PDFS / f"print-dammit-how-to-{who}.pdf"
    nm = {"mom": "Mom", "casey": "Zanetta", "jason": "Jason"}[who]
    m.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=f"Print Dammit how-to ({nm}).pdf")
    m.add_attachment((PDFS / f"{who}-transcript.txt").read_bytes(), maintype="text", subtype="plain", filename=f"Print Dammit video transcript ({nm}).txt")
    if who in SEND:                       # 12-21 Jason: "send mine" -> sent now, no draft
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as sm:
            sm.starttls(); sm.login(FROM, app_password()); sm.send_message(m)
        done.append(f"{who}: sent")
    elif who in LATER:                    # "moms at 5:25 pm" -> saved for pd_send_later.py (cron), no draft
        LATERDIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        f = LATERDIR / f"{who}.eml"; f.write_bytes(m.as_bytes()); f.chmod(0o600)
        done.append(f"{who}: waiting in {f.name}")
    else:
        im.append(box, "\\Draft", imaplib.Time2Internaldate(time.time()), m.as_bytes())
        done.append(f"{who}: draft")
im.logout()
print(f"old drafts removed: {gone};", "; ".join(done))
