"""2026-12-06: register Nextcloud (cloud.example.com) as an SSO client of auth-nuc.

Run on the NUC: python3 add_nextcloud_oidc_client.py
Adds one entry to OIDC_CLIENTS in ~/nuc-homelab/docker-compose.yml and one Pass reference
(no value) to ~/nuc-homelab/secrets.refs. Backups go to ~/archive/2026-12-06/ first.
The secret itself lives only in Proton Pass: "NUC services/OIDC client nextcloud (2026-12-06)".
Redirect URI is Nextcloud user_oidc's callback; auth-nuc matches redirect URIs exactly.
"""
import shutil
from pathlib import Path

home = Path.home()
arch = home / "archive/2026-12-06"
arch.mkdir(parents=True, exist_ok=True)
compose = home / "nuc-homelab/docker-compose.yml"
refs = home / "nuc-homelab/secrets.refs"
shutil.copy2(compose, arch / "docker-compose.yml.before-nextcloud-oidc")
shutil.copy2(refs, arch / "secrets.refs.before-nextcloud-oidc")

s = compose.read_text()
old = '        {"id":"actual","secret":"${OIDC_SECRET_ACTUAL:-}","redirect_uris":["https://money.example.com/openid/callback"]}]\n'
new = ('        {"id":"actual","secret":"${OIDC_SECRET_ACTUAL:-}","redirect_uris":["https://money.example.com/openid/callback"]},\n'
       '        {"id":"nextcloud","secret":"${OIDC_SECRET_NEXTCLOUD:-}","redirect_uris":["https://cloud.example.com/apps/user_oidc/code"]}]\n')
assert s.count(old) == 1, "OIDC_CLIENTS tail not found exactly once"
compose.write_text(s.replace(old, new))

r = refs.read_text()
assert "OIDC_SECRET_NEXTCLOUD=" not in r
if not r.endswith("\n"):
    r += "\n"
r += "OIDC_SECRET_NEXTCLOUD=pass://NUC services/OIDC client nextcloud (2026-12-06)/password\n"
refs.write_text(r)
print("ok")
