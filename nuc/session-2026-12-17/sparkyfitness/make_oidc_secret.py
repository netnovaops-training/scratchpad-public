"""Create the SparkyFitness OIDC client secret in Proton Pass (NUC services). Value never printed."""
import json
import secrets
import subprocess

title = "SparkyFitness OIDC client secret"
tpl = {"title": title, "username": "fitness", "email": None, "password": secrets.token_urlsafe(40),
       "totp_uri": None, "urls": ["https://fitness.example.com/api/auth/sso/callback/household"],
       "extra_fields": []}
r = subprocess.run(["pass-cli", "item", "create", "login", "--vault-name", "NUC services", "--from-template", "-"],
                   input=json.dumps(tpl), text=True, capture_output=True)
print(title, "rc", r.returncode, "err" if r.stderr.strip() else "")
