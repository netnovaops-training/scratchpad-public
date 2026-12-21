#!/usr/bin/env python3
"""nuc_alert_mail.py - email Jason the notes that root jobs leave in ~/swap-care.alert, then remove them (2026-11-18).

Root scripts (swap-care.sh) cannot read Proton Pass (the Pass session belongs to user server), so they only
write a note file; this runs as server (cron 20 5 * * *), sends the note with the same Gmail app password
item as weekly_updates.py (read at send time, never printed), and moves the note to the trash on success.
Nothing to send -> silent. Failure-only by design: Jason 11-18 "only send emails when there's a failure".
OUTCOME: (2026-11-18) first version.
"""
import pathlib
import smtplib
import socket
import subprocess
from email.message import EmailMessage

from weekly_updates import GMAIL, gmail_app_password

# restore-drill.alert added 2026-11-18 (T0004 step 4): ~/bin/restore-drill.sh writes it only when the
# monthly restore drill fails; a passing drill sends nothing.
NOTES = [pathlib.Path.home() / "swap-care.alert", pathlib.Path.home() / "restore-drill.alert",
         # break-finder.alert added 2026-11-18 (T0004 step 5): break_finder_daily.py, newly missing paths only
         pathlib.Path.home() / "break-finder.alert",
         # kopia-nuc.alert added 2026-11-19 (T0013): ~/bin/kopia-nuc.sh writes it only when the nightly
         # NAS home snapshot fails (ERR trap); tested with a stub docker, see T0013 Review line.
         pathlib.Path.home() / "kopia-nuc.alert",
         # github-merge.alert added 2026-11-19: github_merge.py (cron 05:00 + 17:00 UTC) writes it only when
         # a merge or a gh call fails. A noon failure is mailed at the next 05:20 run.
         pathlib.Path.home() / "github-merge.alert",
         # github-stable.alert added 2026-11-19: github_stable.py (05:30 + 17:30 UTC) writes it on errors only.
         pathlib.Path.home() / "github-stable.alert",
         # download-scan.alert added 2026-11-23: download_scan.py writes one line per QUARANTINED download.
         pathlib.Path.home() / "alerts" / "download-scan.alert",
         # vpn-watch.alert added 2026-11-23: vpn_watch.py (cron */5), sent at once on a VPN change
         pathlib.Path.home() / "alerts" / "vpn-watch.alert",
         # abyss.alert added 2026-11-24 (Abyss step 5): abyss_alert.py (cron */2) moves the Abyss container's
         # "opened"/"burned" lines here and sends them at once. No recipient email in it (Abyss masks them).
         pathlib.Path.home() / "alerts" / "abyss.alert"]
# 2026-11-21 (overnight doc review): every ~/*.alert file is mailed now, not only the ones listed above.
# BEFORE: a new alert needed a hand-added line here, and runtime_bumps_1am.sh's runtime-bumps.alert was never
# added, so its 11-20 06:00 note ("a Python 3.15 PR was left open") was never sent. The list above stays as
# the record of which job writes which file (and keeps their order first).
NOTES = NOTES + sorted(p for p in pathlib.Path.home().glob("*.alert") if p not in NOTES)

for note in NOTES:
    if not note.exists() or not note.read_text().strip():
        continue
    msg = EmailMessage()
    msg["Subject"] = f"{socket.gethostname()}: {note.stem} needs a look"
    msg["From"] = f"Homelab <{GMAIL}>"
    msg["To"] = GMAIL
    msg.set_content(note.read_text())
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(GMAIL, gmail_app_password())
        s.send_message(msg)
    subprocess.run(["trash-put", str(note)], check=False)
    print("sent", note)
