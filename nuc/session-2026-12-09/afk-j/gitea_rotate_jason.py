"""Ticket 59 (afk run j, 2026-12-09; Jason: "Can you change it and put it into my vault").

New Gitea password for user Jason, stored in Proton Pass vault "Rotated", item "Gitea (NUC) - Jason admin",
field "password". Never prints the value: only lengths, equality and HTTP status.
Order: Pass first (Pass keeps the old value in item history), then Gitea (stdin over ssh, never in argv on the PC),
then a login test against Gitea's API from the NUC (again over stdin).
"""
import secrets
import string
import subprocess
import sys

VAULT, ITEM, USER = "Rotated", "Gitea (NUC) - Jason admin", "Jason"
NUC = "server@100.64.0.10"
GITEA = "nuc-homelab-gitea-1"

alphabet = string.ascii_letters + string.digits + "-_.~"
pw = "".join(secrets.choice(alphabet) for _ in range(28))


def run(args, inp=None):
    r = subprocess.run(args, input=inp, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


rc, _, err = run(["pass-cli", "item", "update", "--vault-name", VAULT, "--item-title", ITEM, "--field", f"password={pw}"])
print("pass update rc", rc, err.strip()[:120].replace(pw, "<pw>"))
if rc:
    sys.exit(1)
rc, out, _ = run(["pass-cli", "item", "view", "--vault-name", VAULT, "--item-title", ITEM, "--field", "password"])
same = out.strip() == pw
print("pass read-back rc", rc, "len", len(out.strip()), "matches", same)
if not same:
    sys.exit(2)

change = (f"docker exec -i -u git {GITEA} sh -c 'read -r P; gitea admin user change-password "
          f"--username {USER} --password \"$P\" --must-change-password=false'")
rc, out, err = run(["ssh", NUC, change], inp=pw + "\n")
print("gitea change rc", rc, (out + err).strip()[-160:].replace(pw, "<pw>"))
if rc:
    sys.exit(3)

test = ("read -r P; curl -s -o /dev/null -w '%{http_code}' -u " + USER + ":\"$P\" "
        "http://127.0.0.1:3000/api/v1/user")
rc, out, _ = run(["ssh", NUC, test], inp=pw + "\n")
print("login test HTTP", out.strip())
