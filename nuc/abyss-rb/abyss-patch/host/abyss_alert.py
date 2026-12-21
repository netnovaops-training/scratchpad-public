#!/usr/bin/env python3
"""abyss_alert.py - every 2 minutes: mail Jason the Abyss "opened"/"burned" lines (Abyss step 5, 2026-11-24).

    */2 * * * * /usr/bin/python3 /home/user/learning-src/abyss_alert.py >> /home/user/logs/abyss-alert.log 2>&1

The abyss container cannot mail (the Gmail app password is read from Proton Pass, whose session belongs to user server
on the host), so it only appends a line to /alerts/abyss.alert, which is ~/alerts/abyss-in/ on the host (a folder of
its own: the container can write nothing else in ~/alerts). This job, like vpn_watch.py:
  1. renames ~/alerts/abyss-in/abyss.alert away (atomic; the container's next line starts a new file, none is lost),
  2. appends those lines to ~/alerts/abyss.alert, then deletes the taken copy (unlink; was trash-put before 11-24),
  3. runs nuc_alert_mail.py, which mails every pending note (abyss.alert is in its list) and trashes it once sent.
Nothing new -> silent, nothing mailed. The lines carry no email address (Abyss masks any typed as a label) and this
script prints only a count, never the lines.
Variables: INBOX (the container's file), NOTE (what the mailer sends), TAKEN (the renamed copy being moved).
"""
import os
import pathlib
import subprocess

H = pathlib.Path.home()
INBOX = H / "alerts" / "abyss-in" / "abyss.alert"
NOTE = H / "alerts" / "abyss.alert"
TAKEN = INBOX.with_name("abyss.alert.taking")


def main():
    if TAKEN.exists():                      # a run that died after the rename: finish moving it first
        pass
    elif INBOX.exists() and INBOX.stat().st_size:
        os.rename(INBOX, TAKEN)
    else:
        return
    lines = TAKEN.read_text(encoding="utf-8", errors="replace")
    with NOTE.open("a", encoding="utf-8") as a:
        a.write(lines if lines.endswith("\n") else lines + "\n")
    os.chmod(NOTE, 0o600)
    # Audit 13 (2026-11-24): unlink, not trash-put. The taken lines are already appended to NOTE (mailed, then
    # trashed by the mailer); a trash copy only kept a second plaintext copy of the alert for 30 days.
    TAKEN.unlink()
    print(f"abyss_alert: {lines.count(chr(10))} line(s) queued; mailing")
    subprocess.run(["python3", str(H / "learning-src" / "nuc_alert_mail.py")], cwd=H / "learning-src",
                   capture_output=True, timeout=120)


if __name__ == "__main__":
    main()
