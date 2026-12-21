"""Create the PiGallery2 OIDC client secret in Proton Pass (NUC services). Value never printed."""
import json
import secrets
import subprocess

title = "PiGallery2 OIDC client secret"
tpl = {"title": title, "username": "gallery", "email": None, "password": secrets.token_urlsafe(40),
       "totp_uri": None, "urls": ["https://gallery.example.com/pgapi/auth/oidc/callback"],
       "extra_fields": []}
r = subprocess.run(["pass-cli", "item", "create", "login", "--vault-name", "NUC services", "--from-template", "-"],
                   input=json.dumps(tpl), text=True, capture_output=True)
print(title, "rc", r.returncode, "err" if r.stderr.strip() else "")
