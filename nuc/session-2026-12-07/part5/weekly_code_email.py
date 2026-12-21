#!/usr/bin/env python3
"""weekly_code_email.py - ticket system v2 part 5 (2026-12-07): Jason's Friday 10:00 email about his code and tickets.

Jason 12-07: "emails go out Friday", "weekly email at 10 am". One plain email to Jason only:
  - pull requests this week from ~/scans/pr_queue.log (opened / merged / problems), newest problems first
  - what is still waiting, and what the top ticket (P1-OPS-code-waiting-for-jason) says to fix
  - tickets closed this week (from tickets/closed/, by their Closed history line)
Sent through weekly_email.smtp_send (Jason's Gmail app password read from Proton Pass at run time, never printed).
    weekly_code_email.py --preview   print the text, send nothing
    weekly_code_email.py --send      send now (cron: 0 10 * * 5, NUC local time = America/New_York)
"""
import datetime as dt
import pathlib
import re
import sys
from email.message import EmailMessage

HOME = pathlib.Path.home()
sys.path.insert(0, str(HOME / "nuc-homelab" / "bin"))
sys.path.insert(0, str(HOME / "learning-src"))
import tickets_lib as tl  # noqa: E402

LOG = HOME / "scans" / "pr_queue.log"
TO = "user3@example.com"
NOW = dt.datetime.now()
SINCE = NOW - dt.timedelta(days=7)


def pr_lines():
    """(opened, merged, problems, waiting) from the last 7 days of pr_queue.log; waiting/problems from the LAST run."""
    opened, merged, last_block = [], [], []
    if not LOG.exists():
        return opened, merged, [], []
    block = []
    for line in LOG.read_text("utf-8", "replace").splitlines():
        m = re.match(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\] pr_queue", line)
        if m:
            when = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M")
            block = [] if when >= SINCE else None
            if block is not None:
                last_block = block
            continue
        if block is None:
            continue
        s = line.strip()
        block.append(s)
        if s.startswith("opened PR"):
            opened.append(s)
        elif s.startswith("merged PR"):
            merged.append(s)
    problems = [s[len("PROBLEM "):] for s in last_block if s.startswith("PROBLEM ")]
    waiting = [s for s in last_block if s.startswith("waiting")]
    return opened, merged, problems, waiting


def closed_this_week():
    out = []
    for t in tl.all_tickets(closed=True):
        if not t["closed"]:
            continue
        for h in t["history"]:
            m = re.search(r"Closed: \((\d{4}-\d{2}-\d{2})", h)
            if m and dt.datetime.strptime(m.group(1), "%Y-%m-%d") >= SINCE.replace(hour=0, minute=0):
                out.append(f"#{t['fields'].get('ID', '?')} {t['fields'].get('Title', t['name'])}")
                break
    return out


def build():
    opened, merged, problems, waiting = pr_lines()
    closed = closed_this_week()
    parts = [f"Your code and tickets, week ending {NOW:%A %B %d}", ""]

    def section(title, rows, empty):
        parts.append(f"{title} ({len(rows)})")
        parts.extend(["  - " + r for r in rows[:40]] or ["  " + empty])
        parts.append("")
    section("Needs you: fix, merge and push again", problems, "Nothing. Every change merged or is still in its review wait.")
    section("Still in the review wait", waiting, "Nothing waiting.")
    section("Merged this week", merged, "No merges.")
    section("Pull requests opened this week", opened, "None opened.")
    section("Tickets closed this week", closed, "None closed.")
    parts.append("Tickets: https://example.com/tickets/   Top ticket: #questions and the Code waiting ticket.")
    return "\n".join(parts)


def main():
    text = build()
    if "--send" not in sys.argv:
        print(text)
        return
    import weekly_email as we  # Gmail send + app password from Pass
    msg = EmailMessage()
    msg["Subject"] = f"Weekly: code and tickets ({NOW:%b %d})"
    msg["From"] = f"Homelab <{we.GMAIL}>"
    msg["To"] = TO
    msg.set_content(text)
    we.smtp_send(msg)
    print(f"[{NOW:%Y-%m-%d %H:%M}] sent to Jason ({len(text)} chars)")


if __name__ == "__main__":
    main()
