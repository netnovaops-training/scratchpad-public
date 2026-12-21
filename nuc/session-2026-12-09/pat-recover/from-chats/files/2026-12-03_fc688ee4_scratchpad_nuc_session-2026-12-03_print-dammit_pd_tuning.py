#!/usr/bin/env python3
"""pd_tuning.py (2026-12-03): Print Dammit tuning report, emailed to Jason. Runs on the NUC from cron.

Jason 12-03: "fine tune it for a few weeks, more heavy on the first few, then only lightly tuning as we go".
So: WEEKLY until 2026-12-28 (3 weeks), then MONTHLY (first Monday). Cron fires every Monday 08:00 Pacific; this
script decides whether today is a report day (--force skips that check).
Reads Mom's 👍 / "fix this" notes from pat (GET /api/feedback over Tailscale, as the NUC = the only address pat
trusts), groups them by layout (job / receipt / flyer / va / other / plain), emails one plain summary.
Jason pastes it to Claude, who tunes SKILLS in skills.py. Nothing is sent when there is no feedback.
Sent from Jason's Gmail with the app password in Proton Pass ("API keys" / "Gmail app password (weekly email)"),
read at send time through ~/bin/pass, never printed or stored (same as learning-src/weekly_email.py).
Usage: pd_tuning.py [--force] [--dry-run]     Status: written + dry-run tested 2026-12-03.
"""
import datetime as dt
import json
import smtplib
import subprocess
import sys
import urllib.request
from collections import defaultdict
from email.message import EmailMessage
from pathlib import Path

PAT = "http://100.64.0.17:8790"
TO = FROM = "user3@example.com"
HEAVY_UNTIL = dt.date(2026, 12, 28)


def report_day(today):
    """Weekly while tuning is heavy; afterwards only the first Monday of the month."""
    return today <= HEAVY_UNTIL or today.day <= 7


def fetch(days):
    """Feedback rows from pat for the last `days` days."""
    req = urllib.request.Request(f"{PAT}/api/feedback?days={days}",
                                 headers={"X-Auth-Email": "user1@example.com"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def build(rows, days):
    """Plain-text report body."""
    by = defaultdict(list)
    for r in rows:
        by[(r.get("layout") or "plain").split(",")[0]].append(r)
    good = sum(r["good"] for r in rows)
    lines = [f"Print Dammit tuning report: last {days} days", f"{len(rows)} notes: {good} 👍, {len(rows) - good} fix", ""]
    for layout in sorted(by):
        rs = by[layout]
        lines.append(f"== {layout}: {sum(r['good'] for r in rs)} 👍 / {sum(not r['good'] for r in rs)} fix")
        for r in rs:
            if not r["good"]:
                when = dt.datetime.fromtimestamp(r["at"]).strftime("%a %b %d")
                lines.append(f"  - {when} {r['by']} on \"{r['name']}\": {r['note']}")
        lines.append("")
    lines.append("To tune: paste this to Claude (skills.py SKILLS on pat, ~/print-dammit).")
    return "\n".join(lines)


def app_password():
    """Gmail app password from Proton Pass (16 letters), never printed."""
    r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", "API keys", "--item-title",
                        "Gmail app password (weekly email)", "--field", "password"],
                       capture_output=True, text=True, timeout=90)
    pw = "".join(c for c in r.stdout if c.isalnum())
    if r.returncode or len(pw) != 16:
        sys.exit("No usable Gmail app password in Pass; nothing sent.")
    return pw


def main():
    force, dry = "--force" in sys.argv, "--dry-run" in sys.argv
    today = dt.date.today()
    if not force and not report_day(today):
        return print(f"{today}: not a report day")
    days = 7 if today <= HEAVY_UNTIL else 35
    rows = fetch(days)
    if not rows:
        return print(f"{today}: no feedback in {days} days, nothing sent")
    body = build(rows, days)
    if dry:
        return print(body)
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = f"Print Dammit tuning: {len(rows)} notes", FROM, TO
    msg.set_content(body)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(FROM, app_password())
        s.send_message(msg)
    print(f"{today}: sent {len(rows)} notes")


if __name__ == "__main__":
    main()
