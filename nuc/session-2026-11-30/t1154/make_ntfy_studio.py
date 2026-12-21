"""make_ntfy_studio.py - T1154: ntfy account "studio" on the Pi, write-only on topic "studio", and its token straight
into Pass ("NUC services" / "ntfy studio token (Pi, 2026-12-01)" / "API Key"). Run on the PC: python -I make_ntfy_studio.py
Why: the Pi's ntfy is auth-default-access deny-all, so anonymous posts get 403 (tested 12-01 on "studio" and
"pi-alerts"). Same shape as the "kuma" account in ~/stack/ntfy-users.sh: a machine gets write-only on one topic.
The password is random and thrown away (the token is what is used). Nothing is printed but lengths and return codes.
OUTCOME: see T1154 Review in TODO-ALL.md.
"""
import json
import os
import re
import secrets
import subprocess
import sys

PI = ["ssh", "-T", "-p", "1143", "jason@100.64.0.11"]


def pi(cmd, stdin=None):
    """Run one command on the Pi; returns (rc, stdout, stderr)."""
    p = subprocess.run(PI + [cmd], input=stdin, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


rc, out, _ = pi("docker exec ntfy ntfy user list")
if "user studio" in out:
    sys.exit("ntfy user 'studio' already exists; nothing changed")
pw = secrets.token_urlsafe(24)
rc, _, err = pi("read -r P; docker exec -e NTFY_PASSWORD=\"$P\" ntfy ntfy user add --role=user studio", pw + "\n")
pw = None
print("user add rc", rc, err.strip()[-80:])
rc, _, err = pi("docker exec ntfy ntfy access studio studio wo")
print("access rc", rc)
rc, out, err = pi("docker exec ntfy ntfy token add studio")
m = re.search(r"\btk_[A-Za-z0-9]+\b", out)
if not m:
    sys.exit(f"no token in output (rc {rc})")
tok = m.group(0)
tpl = {"title": "ntfy studio token (Pi, 2026-12-01)",
       "note": "ntfy on the Pi: user 'studio', write-only on topic 'studio' (T1154 inbox notices).",
       "sections": [{"section_name": "Key", "fields": [{"field_name": "API Key", "field_type": "hidden", "value": tok}]}]}
p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "NUC services"],
                   input=json.dumps(tpl), capture_output=True, text=True,
                   env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
print("token length", len(tok), "| pass rc", p.returncode, (p.stderr or "").strip()[:100])
tok = None
