#!/usr/bin/env python3
"""rotate_oidc_pass.py - new OIDC client secrets, stored only in Proton Pass (2026-11-24).

Why: the 11 client secrets in OIDC_CLIENTS (~/nuc-homelab/auth.nuc.env) leaked into a
transcript on 2026-11-24. Jason: "Remove the wiki, rotate the secrets." wikijs, jasonwiki
and immich (Immich no longer runs; PhotoPrism took photos.) get NO new secret: their
entries are dropped. The other 8 get a new secrets.token_urlsafe(32) each.

What it does, per client: make the value in memory, save it to Pass (vault "NUC services",
title "OIDC client <name> (2026-11-24)") through stdin, read it back and compare by
fingerprint, then add a pass:// reference to ~/nuc-homelab/secrets.refs so ~/bin/dc injects
it at start. Never prints a value: only length + 8-char sha256 fingerprint.
Idempotent: a client whose Pass item already exists is not re-made.

Run on the NUC: python3 rotate_oidc_pass.py
Outcome 2026-11-24: see CHANGES.md next to this file.
"""
import hashlib
import json
import pathlib
import secrets
import subprocess
import sys

H = pathlib.Path.home()
VAULT = "NUC services"
REFS = H / "nuc-homelab" / "secrets.refs"
# client id -> env var name the compose files interpolate
CLIENTS = {
    "stirling-pdf": "OIDC_SECRET_STIRLING",
    "tandoor": "OIDC_SECRET_TANDOOR",
    "kavita": "OIDC_SECRET_KAVITA",
    "homebox": "OIDC_SECRET_HOMEBOX",
    "jellyfin": "OIDC_SECRET_JELLYFIN",
    "audiobookshelf": "OIDC_SECRET_ABS",
    "synology-dsm": "OIDC_SECRET_DSM",
    "actual": "OIDC_SECRET_ACTUAL",
}


def fp(v):
    """8-char sha256 fingerprint, safe to show."""
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def pas(*a, inp=None):
    """Run ~/bin/pass (fs key provider + relogin wrapper); output is captured, never shown."""
    return subprocess.run([str(H / "bin" / "pass"), *a], input=inp, capture_output=True, text=True)


def title(cid):
    return f"OIDC client {cid} (2026-11-24)"


def main():
    refs = REFS.read_text()
    add = []
    for cid, var in CLIENTS.items():
        t = title(cid)
        have = pas("item", "view", "--vault-name", VAULT, "--item-title", t, "--field", "password")
        if have.returncode == 0 and have.stdout.strip():
            v = have.stdout.strip()
            print(f"{cid}: already in Pass (len {len(v)}, fp {fp(v)})")
        else:
            v = secrets.token_urlsafe(32)
            tpl = {"title": t, "username": cid, "email": None, "password": v, "totp_uri": None,
                   "urls": ["https://example.org/auth/oidc"], "extra_fields": []}
            c = pas("item", "create", "login", "--vault-name", VAULT, "--from-template", "-",
                    inp=json.dumps(tpl))
            if c.returncode != 0:
                sys.exit(f"{cid}: Pass create failed (rc {c.returncode}); stopping")
            back = pas("item", "view", "--vault-name", VAULT, "--item-title", t,
                       "--field", "password").stdout.strip()
            ok = fp(back) == fp(v)
            print(f"{cid}: saved, read-back {'matches' if ok else 'DIFFERS'} (len {len(v)}, fp {fp(v)})")
            if not ok:
                sys.exit("read-back mismatch; stopping")
        if f"\n{var}=" not in "\n" + refs:
            add.append(f"{var}=pass://{VAULT}/{t}/password")
    if add:
        REFS.write_text(refs.rstrip("\n") + "\n# OIDC client secrets (2026-11-24 rotation), read by auth-nuc and each app\n"
                        + "\n".join(add) + "\n")
    print(f"secrets.refs: {len(add)} references added")


if __name__ == "__main__":
    main()
