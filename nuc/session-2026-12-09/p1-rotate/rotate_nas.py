"""SUPERSEDED 2026-12-09: the NAS step pipes from Windows text mode and adds a carriage return. Use nas_setpw.sh on the NUC.
"""
"""Rotate the NAS 'homelab' SMB password (2026-12-09, P1-SEC-pc-old-env-backups-hold-every).
1) new 32-char alnum value, 2) written to BOTH Pass items that hold it, 3) read back and compared
in-process, 4) set on the Synology over ssh stdin (via the NUC). Prints lengths/rc only."""
import os, secrets, string, subprocess, sys
os.environ["PROTON_PASS_KEY_PROVIDER"] = "fs"
ITEMS = [("API keys", "ai-stack NAS_HOMELAB_PASSWORD"), ("NUC services", "NAS homelab SMB password")]
pw = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
for vault, title in ITEMS:
    r = subprocess.run(["pass-cli", "item", "update", "--vault-name", vault, "--item-title", title,
                        "--field", "password=" + pw], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"pass update failed for {vault}/{title}: rc {r.returncode}")
    back = subprocess.run(["pass-cli", "item", "view", "--vault-name", vault, "--item-title", title,
                           "--field", "password"], capture_output=True, text=True).stdout.strip()
    if back != pw:
        sys.exit(f"read-back mismatch for {vault}/{title} (len {len(back)}); NAS NOT changed")
    print("pass ok:", vault, "/", title)
nas = ("ssh -o BatchMode=yes -p 850 root@192.168.1.68 "
       "'read -r P; /usr/syno/sbin/synouser --setpw homelab \"$P\" >/dev/null; echo nas rc $?'")
r = subprocess.run(["ssh", "server@100.64.0.10", nas], input=pw + "\n", capture_output=True, text=True)
print(r.stdout.strip(), "| ssh rc", r.returncode)
