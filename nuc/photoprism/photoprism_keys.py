#!/usr/bin/env python3
"""photoprism_keys.py - make PhotoPrism's three passwords, stored only in Proton Pass (2026-11-24).

Step 2 of plan functional-greeting-horizon: PhotoPrism on the NUC. Makes the MariaDB user password, the MariaDB
root password and the PhotoPrism admin ("jason") password with Python `secrets`, holds each in a variable, saves
it to Pass vault "NUC services" through stdin (`~/bin/pass item create login --from-template -`), reads it back
and compares fingerprints (never values), then adds a pass:// reference to ~/nuc-homelab/secrets.refs.
Nothing is printed except lengths and 8-char fingerprints. Re-running skips items that already exist.
Pattern copied from ~/learning-src/abyss_shlink_key.py (verified working 2026-11-24).
"""
import hashlib, json, pathlib, secrets, subprocess, sys

H = pathlib.Path.home()
VAULT = "NUC services"
REFS = H / "nuc-homelab" / "secrets.refs"
URL = "https://photos.home.example.net"
# env var name -> (Pass item title, username stored in the item)
ITEMS = {
    "PHOTOPRISM_DB_PASSWORD": ("NUC PHOTOPRISM_DB_PASSWORD (2026-11-24)", "photoprism"),
    "PHOTOPRISM_DB_ROOT_PASSWORD": ("NUC PHOTOPRISM_DB_ROOT_PASSWORD (2026-11-24)", "root"),
    "PHOTOPRISM_ADMIN_PASSWORD": ("PhotoPrism admin jason (2026-11-24)", "jason"),
}


def fp(v):
    """First 8 hex chars of SHA-256: enough to compare, useless to an attacker."""
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def pas(*a, inp=None):
    """Run the NUC pass wrapper; output is captured, never echoed."""
    return subprocess.run([str(H / "bin" / "pass"), *a], input=inp, capture_output=True, text=True)


def main():
    refs = REFS.read_text()
    for var, (title, user) in ITEMS.items():
        exists = pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "username").returncode == 0
        if exists:
            print(f"{var}: already in Pass, kept")
        else:
            # token_urlsafe: letters, digits, - and _ only, so no quoting trouble in compose or the MariaDB CLI.
            val = secrets.token_urlsafe(24)
            tpl = {"title": title, "username": user, "email": None, "password": val, "totp_uri": None,
                   "urls": [URL], "extra_fields": []}
            c = pas("item", "create", "login", "--vault-name", VAULT, "--from-template", "-", inp=json.dumps(tpl))
            if c.returncode != 0:
                sys.exit(f"{var}: Pass create failed (rc {c.returncode}); nothing saved")
            back = pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "password").stdout.strip()
            ok = fp(back) == fp(val)
            print(f"{var}: saved, read back {'matches' if ok else 'DIFFERS'} (len {len(val)}, fp {fp(val)})")
            if not ok:
                sys.exit("read-back differs; stop")
        if f"\n{var}=" not in "\n" + refs:
            refs = refs.rstrip("\n") + f"\n{var}=pass://{VAULT}/{title}/password\n"
            REFS.write_text(refs)
            print(f"secrets.refs: {var} reference added")


if __name__ == "__main__":
    main()
