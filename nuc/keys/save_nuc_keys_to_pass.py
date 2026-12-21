#!/usr/bin/env python3
"""save_nuc_keys_to_pass.py - copy the NUC secrets rotated on 2026-11-23 into Proton Pass (vault "NUC services").

    python3 ~/learning-src/save_nuc_keys_to_pass.py

The env files are the live copies; this makes the backup copy Jason asked for in pass-cli-safety ("Store the value
in Proton Pass"). Each value goes in as a NEW login item "NUC <NAME> (2026-11-23)" through
`~/bin/pass item create login --from-template -` (whole item on stdin, never on a command line), then is read
back with `--field password` and compared by fingerprint. Nothing is printed but titles, lengths, fingerprints.
An item that already exists is skipped (safe to run again).
Variables: KEYS (name -> env file), H (home), fp().
"""
import hashlib
import json
import pathlib
import re
import subprocess
import time

H = pathlib.Path.home()
KEYS = {"AUTH_SECRET": "nuc-homelab/auth.nuc.env", "SERVICE_KEY": "nuc-homelab/auth.nuc.env",
        "PAPERLESS_SECRET_KEY": "nuc-homelab/paperless.env", "PORTAINER_AGENT_SECRET": "nuc-homelab/.env"}
DATE = time.strftime("%F")


def fp(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def pas(*args, inp=None):
    return subprocess.run([str(H / "bin" / "pass"), *args], input=inp, capture_output=True, text=True)


for name, rel in KEYS.items():
    value = re.search(rf"^{name}=(.*)$", (H / rel).read_text(), re.M).group(1).strip()
    title = f"NUC {name} ({DATE})"
    if pas("item", "view", "--vault-name", "NUC services", "--item-title", title, "--field", "username").returncode == 0:
        print(f"{title}: already in Pass, skipped")
        continue
    tpl = {"title": title, "username": name, "email": None, "password": value, "totp_uri": None, "urls": [],
           "extra_fields": []}
    r = pas("item", "create", "login", "--vault-name", "NUC services", "--from-template", "-", inp=json.dumps(tpl))
    if r.returncode != 0:
        print(f"{title}: create failed (rc {r.returncode})")
        continue
    back = pas("item", "view", "--vault-name", "NUC services", "--item-title", title, "--field", "password").stdout.strip()
    print(f"{title}: saved, read back {'matches' if fp(back) == fp(value) else 'DIFFERS'} (len {len(value)}, fp {fp(value)})")
