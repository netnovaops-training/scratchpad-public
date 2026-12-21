#!/usr/bin/env python3
"""One-shot reminder for Jason, sent to his Proton inbox 5 minutes into the 12/17/2026 intake call
with Luke (call 2:30 PM Pacific = 5:30 PM on the NUC, which runs America/New_York).

Cron (NUC): 35 17 17 12 * cd $HOME/scheduled && python3 luke_intake_mail.py >> luke_intake_mail.log 2>&1
Runs only on 2026-12-17 and only once (marker file), so the yearly cron line can never resend.
Sends through weekly_email.smtp_send (Gmail app password read from Proton Pass at run time).
Written 2026-12-14 at Jason's request; fee figures checked on ssa.gov the same day.
"""
import datetime as dt
import pathlib
import sys
from email.message import EmailMessage

HOME = pathlib.Path.home()
sys.path.insert(0, str(HOME / "learning-src"))
MARK = HOME / "scheduled" / "luke_intake_mail.sent"

TEXT = """Jason, you're 5 minutes into the intake with Luke. Things to ask about money help:

1. A representative payee for your Social Security.
   - Family can't take it on (Mom, Casey), so ask for an ORGANIZATION payee: a nonprofit or
     agency that gets your check, pays rent and bills first, and gives you the rest.
   - You ask at your local Social Security office. SSA decides whether you need one.
   - Ask Luke: "Do you know a good organizational payee near me?"
   - The fee: an organization may charge up to 10% of your monthly benefit or $57 a month
     (2026), whichever is LESS. Some charge less or nothing. Ask each one.

2. Or set it up yourself (works right away):
   - Check lands in an account that only pays bills.
   - Autopay rent, phone and power the day after payday.
   - Move only what's left to a second account or card for spending.

3. Tell Luke why: impulse spending makes it hard to keep bills paid.

Source: ssa.gov/OACT/COLA/RepPayee.html
"""


def main() -> None:
    today = dt.date.today()
    if today != dt.date(2026, 12, 17) or MARK.exists():
        print(f"{dt.datetime.now():%F %T} skip (date {today}, marker {MARK.exists()})")
        return
    import weekly_email as we  # Gmail send + app password from Pass
    msg = EmailMessage()
    msg["Subject"] = "Intake with Luke: ask about money help (payee)"
    msg["From"] = f"Jason <{we.GMAIL}>"
    msg["To"] = "user1@example.com"
    msg.set_content(TEXT)
    we.smtp_send(msg)
    MARK.write_text(f"{dt.datetime.now():%F %T}\n")
    print(f"{dt.datetime.now():%F %T} sent")


if __name__ == "__main__":
    main()
