#!/usr/bin/env python3
"""Guest idle timer (Jason 2026-12-17: "If Alejandro has not signed on in 24 hours start a timer to suspend his account").

For each watched guest: once their invite is 24 h old and still unredeemed with no passkey, set their
account_expires to now + GRACE (only ever shortens it). auth reads passkeys-com.json per request, and an
expired guest gets nothing, so that IS the suspension. Re-run is safe: a started timer is left alone.
Undo: admin/people -> the guest's last day, or the new-invite-link ticket.
Cron: hourly. Log: ~/logs/guest-idle.log. --dry-run prints what it would do.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

AUTH = Path.home() / "nuc-homelab/auth-data"
# 2026-12-17 18:35 Jason: "the 24 hour timer should not apply" to Alejandro (his access was extended +7 days instead).
# Nobody is watched now. Note: while watching, every hourly run failed with PermissionError (passkeys-com.json is
# 999:server 0600); fix that before adding anyone back.
WATCH = []
IDLE = 24 * 3600
GRACE = 24 * 3600


def main(dry: bool) -> None:
    if not WATCH:
        print("nobody watched")
        return
    now = int(time.time())
    invites = json.loads((AUTH / "guest-invites.json").read_text())
    invites = invites if isinstance(invites, list) else invites.get("invites", [])
    pk_path = AUTH / "passkeys-com.json"
    pk = json.loads(pk_path.read_text())
    users = pk["users"] if isinstance(pk, dict) and "users" in pk else pk
    changed = False
    for email in WATCH:
        u = users.get(email) if isinstance(users, dict) else next((x for x in users if x.get("email") == email), None)
        mine = [i for i in invites if i.get("target_email") == email]
        if not u or not mine:
            print(f"{email}: no record, skipped")
            continue
        used = any(i.get("redeemed") for i in mine) or len(u.get("keys", [])) > 0
        first = min(i.get("created", now) for i in mine)
        if used:
            print(f"{email}: signed on, nothing to do")
            continue
        if now - first < IDLE:
            print(f"{email}: idle {(now - first) // 3600} h, timer starts at 24 h")
            continue
        end = now + GRACE
        if u.get("account_expires", 0) and u["account_expires"] <= end:
            print(f"{email}: timer already running, ends {time.strftime('%m-%d %H:%M', time.localtime(u['account_expires']))}")
            continue
        print(f"{email}: no sign-on in 24 h -> account ends {time.strftime('%m-%d %H:%M', time.localtime(end))}")
        if not dry:
            u["account_expires"] = end
            changed = True
    if changed:
        fd, tmp = tempfile.mkstemp(dir=AUTH, prefix=".pk-")
        with os.fdopen(fd, "w") as f:
            json.dump(pk, f, indent=2)
        st = pk_path.stat()
        os.chmod(tmp, st.st_mode & 0o777)
        os.chown(tmp, st.st_uid, st.st_gid)
        os.replace(tmp, pk_path)


if __name__ == "__main__":
    print(time.strftime("%F %T"), end=" ")
    main("--dry-run" in sys.argv)
