"""jellyfin_app_password.py (2026-12-19): give a Jellyfin SSO user a real password for phone/TV apps.

Usage on the NUC (JELLYFIN_API_KEY from Proton Pass via home.refs):
  ~/bin/pass run --env-file ~/nuc-homelab/home-cards/home.refs -- python3 -I jellyfin_app_password.py list
  ~/bin/pass run --env-file ~/nuc-homelab/home-cards/home.refs -- python3 -I jellyfin_app_password.py set <UserName>

"set" makes a random 20-char password, stores it in Proton Pass FIRST (vault "Local accounts",
item "Jellyfin app login - <UserName>"), then sets it on Jellyfin, then proves an app-style
login works. The password is never printed; only lengths and HTTP codes are shown.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8096"
KEY = os.environ["JELLYFIN_API_KEY"]
VAULT = "Local accounts"
CLIENT = 'MediaBrowser Client="pw-setup", Device="nuc", DeviceId="pw-setup-1219", Version="1"'


def call(method, path, body=None, token: str | None = KEY):
    """One Jellyfin API call; returns (status, parsed json or None)."""
    data = json.dumps(body).encode() if body is not None else None
    auth = f'{CLIENT}, Token="{token}"' if token else CLIENT
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Authorization": auth, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, None


def users() -> list:
    return call("GET", "/Users")[1] or []


def main():
    if sys.argv[1] == "list":
        for u in users():
            p = u["Policy"]
            print(u["Name"], "admin=", p["IsAdministrator"], "haspw=", u.get("HasPassword"),
                  "disabled=", p["IsDisabled"], "auth=", p.get("AuthenticationProviderId", "").split(".")[-1])
        return
    name = sys.argv[2]
    u = next(x for x in users() if x["Name"] == name)
    title = f"Jellyfin app login - {name}"
    pas = os.path.expanduser("~/bin/pass")
    # Pass generates and stores it first (never on a command line), so a later failure never
    # leaves a password nobody has. Then it is read back into this process only.
    r = subprocess.run([pas, "item", "create", "login", "--vault-name", VAULT, "--title", title,
                        "--username", name, "--generate-password",
                        "--url", "https://media.example.com"],
                       capture_output=True, text=True)
    print("pass store rc=", r.returncode, (r.stderr or "").strip()[:120])
    if r.returncode != 0:
        sys.exit(1)
    pw = subprocess.run([pas, "item", "view", "--vault-name", VAULT, "--item-title", title,
                         "--field", "password"], capture_output=True, text=True).stdout.strip()
    print("password length from Pass:", len(pw))
    if len(pw) < 12:
        sys.exit("password not read back; Jellyfin unchanged")
    # Admin reset then set: an SSO user's password is unknown, so reset first.
    s1, _ = call("POST", f"/Users/{u['Id']}/Password", {"ResetPassword": True})
    s2, _ = call("POST", f"/Users/{u['Id']}/Password", {"CurrentPw": "", "NewPw": pw})
    print("reset", s1, "set", s2)
    # Prove it: app-style username + password login, no API key.
    s3, body = call("POST", "/Users/AuthenticateByName", {"Username": name, "Pw": pw}, token=None)
    print("app login test", s3, "token received=", bool(body and body.get("AccessToken")))
    if body and body.get("AccessToken"):
        call("POST", "/Sessions/Logout", token=body["AccessToken"])


if __name__ == "__main__":
    main()
