#!/usr/bin/env python3
"""12-21: email the calendar subscribe links (stdin "who link" lines, never printed) to Jason with the how-to.
   ssh pat "docker exec printdammit python3 /app/cal.py new mom" | ... see cal-feed/README in the scratchpad."""
import re
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pd_printer_alerts import FROM, app_password  # noqa: E402

links = {}
for line in sys.stdin.read().split("\n"):
    m = re.fullmatch(r"(mom|jason) (https://msdee\.example\.com/cal/[A-Za-z0-9_-]{30,80}\.ics)", line.strip())
    if m:
        links[m[1]] = m[2]
assert links, "no links"
body = ["Calendar feeds from Print Dammit: appointments found in the mail (VA, Voc Rehab, interviews and the rest),",
        "with full details and reminders 1 day and 2 hours before. Each link is private: anyone with it can read it.", ""]
for who, l in links.items():
    body += [("Mom" if who == "mom" else "Jason") + ":", f"  {l}", ""]
body += ["PROTON CALENDAR (yours): calendar.proton.me > left side, Other calendars + > Add calendar from URL >",
         "  paste a link > Add. Do it for both links if you want to see Mom's too. Proton refreshes it every few hours.",
         "",
         "MOM'S GOOGLE CALENDAR (signed in as her, on a computer or a phone browser in desktop mode):",
         "  calendar.google.com > left side, Other calendars + > From URL > paste Mom's link > Add calendar.",
         "  It shows up on her phone's Google Calendar app by itself (allow ~1 day for the first sync; Google refreshes",
         "  subscribed calendars every 8 to 24 hours).",
         "",
         "If a link ever leaks: tell Claude 'switch off the calendar link' and a new one gets made."]
m = EmailMessage()
m["Subject"], m["From"], m["To"] = "Calendar links: Mom and Jason appointments", FROM, FROM
m.set_content("\n".join(body))
with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
    s.starttls(); s.login(FROM, app_password()); s.send_message(m)
print("emailed:", m["Subject"], sorted(links))
