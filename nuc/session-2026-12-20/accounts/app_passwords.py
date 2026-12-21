#!/usr/bin/env python3
"""app_passwords.py (2026-12-20, ticket P2-OPS-auto-create-app-passwords-jellyfin-navidrome).

Jason 12-19: "When I give access in the future can they have access" -- phone and TV apps (Jellyfin apps, Subsonic
music apps) cannot use the household passkey sign-in; they need a username + password. When a person is NEWLY given
Jellyfin (grant jf) or music (grant music) in admin/people, this makes that password once:
  1. Proton Pass generates it and stores it FIRST, in Jason's "Passwords" vault, titled like Robin Lee's 12-19 items:
     "Jellyfin - <Name> (<date>)" / "Music Navidrome - <Name> (<date>)", username = the person's email. Read back into
     this process only; never printed or written anywhere else.
  2. Jellyfin (NUC :8096): the user named by the email is created (or its password reset) and gets the same folders,
     Live TV and one-session limit as jellyfin_sync.py gives it. Navidrome (Pi :4533): created or password set,
     non-admin, the music library.
  3. An app-style login proves it; the test session is signed out and its device removed (one-session limit).
People who already had a grant when this started are recorded and left alone (their apps may use a password
already); `--person <email>` makes one for them by hand. Owner (apps_unrestricted) is never touched.
A Pass item with that title prefix already there is re-applied, never replaced (no second password).

    ~/bin/pass run --env-file ~/jf-sync/app-pw.refs -- python3 app_passwords.py [--dry-run] [--person EMAIL]
Cron: */5 after jellyfin_sync (no-op unless people.json changed). State ~/jf-sync/app-passwords.json (sha256 of
emails, never plain). Logs name the person by display name only."""
import fcntl
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import jellyfin_sync as js  # noqa: E402  desired(): the folders/live a person gets

PEOPLE = js.PEOPLE
STATE = pathlib.Path(os.environ.get("APP_PW_STATE", "/home/user/jf-sync/app-passwords.json"))
PASS = os.path.expanduser("~/bin/pass")
VAULT = "Passwords"
JF = js.BASE
ND = os.environ.get("ND_URL", "http://100.64.0.11:4533")
DRY = "--dry-run" in sys.argv
ONLY = sys.argv[sys.argv.index("--person") + 1].lower() if "--person" in sys.argv else None
CLIENT = 'MediaBrowser Client="app-pw", Device="nuc", DeviceId="app-pw-check", Version="1"'


def say(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def h(email):
    return hashlib.sha256(email.lower().encode()).hexdigest()[:24]


def http(method, url, body=None, headers=None):
    req = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, None


def jf(method, path, body=None, token=None):
    tok = token or os.environ["JELLYFIN_API_KEY"]
    return http(method, JF + path, body, {"Authorization": f'{CLIENT}, Token="{tok}"'})


def pass_titles():
    r = subprocess.run([PASS, "item", "list", VAULT, "--output", "json", "--filter-state", "active"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("pass item list failed")
    d = json.loads(r.stdout)
    return [i.get("title", "") for i in (d.get("items", []) if isinstance(d, dict) else d)]


def new_password(title, email, url):
    """Pass generates + stores it first; returns it read back (never printed)."""
    r = subprocess.run([PASS, "item", "create", "login", "--vault-name", VAULT, "--title", title, "--username", email,
                        "--generate-password", "--url", url], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"pass create failed rc={r.returncode}")
    return read_password(title)


def read_password(title):
    pw = subprocess.run([PASS, "item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "password"],
                        capture_output=True, text=True).stdout.strip()
    if len(pw) < 12:
        raise RuntimeError("password not read back from Pass")
    return pw


def jellyfin(person, pw):
    email, d = person["email"].lower(), js.desired(person)
    libs = {l["Name"]: l["ItemId"] for l in jf("GET", "/Library/VirtualFolders")[1]}
    u = next((x for x in jf("GET", "/Users")[1] if x["Name"].lower() == email), None)
    if u is None:
        s, u = jf("POST", "/Users/New", {"Name": email, "Password": pw})
        if s != 200 or not u:
            raise RuntimeError(f"jellyfin create {s}")
    pol = dict(u["Policy"])
    pol.update({"IsAdministrator": False, "IsDisabled": False, "EnableAllFolders": False,
                "EnabledFolders": [libs[f] for f in d[0]], "EnableLiveTvAccess": d[1], "MaxActiveSessions": 1})
    s1, _ = jf("POST", f"/Users/{u['Id']}/Policy", pol)     # limits BEFORE the password is usable
    s2, _ = jf("POST", f"/Users/{u['Id']}/Password", {"ResetPassword": True})
    s3, _ = jf("POST", f"/Users/{u['Id']}/Password", {"CurrentPw": "", "NewPw": pw})
    s4, body = http("POST", JF + "/Users/AuthenticateByName", {"Username": email, "Pw": pw},
                    {"Authorization": CLIENT})
    ok = bool(body and body.get("AccessToken"))
    if ok:
        jf("POST", "/Sessions/Logout", token=body["AccessToken"])
        jf("DELETE", "/Devices?id=app-pw-check")                # frees the one-session slot
    return f"policy {s1} reset {s2} set {s3} app login {s4} {'ok' if ok else 'FAILED'}", ok


def navidrome(person, pw):
    email = person["email"].lower()
    name = person.get("name") or email.split("@")[0]
    s, r = http("POST", ND + "/auth/login", {"username": os.environ["ND_USER"], "password": os.environ["ND_PASS"]})
    if s != 200 or not r:
        raise RuntimeError(f"navidrome admin login {s}")
    H = {"x-nd-authorization": "Bearer " + r["token"]}
    users = http("GET", ND + "/api/user", headers=H)[1] or []
    u = next((x for x in users if x["userName"].lower() == email), None)
    body = {"userName": email, "name": name, "email": email, "isAdmin": False, "password": pw}
    if u is None:
        s1, u = http("POST", ND + "/api/user", body, H)
    else:
        s1, _ = http("PUT", ND + f"/api/user/{u['id']}", {**u, **body}, H)
    salt = os.urandom(6).hex()
    tok = hashlib.md5((pw + salt).encode()).hexdigest()
    s2, ping = http("GET", ND + f"/rest/ping?f=json&v=1.16.1&c=app-pw&u={urllib.parse.quote(email)}&t={tok}&s={salt}")
    ok = bool(ping and ping.get("subsonic-response", {}).get("status") == "ok")
    return f"user {s1} subsonic ping {s2} {'ok' if ok else 'FAILED'}", ok


def main():
    lockf = open(str(STATE) + ".lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    raw = PEOPLE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    if st.get("people_sha") == digest and not ONLY and not DRY:
        return 0
    people = [p for p in json.loads(raw) if not p.get("apps_unrestricted")]
    first = "seen" not in st
    seen = st.setdefault("seen", {})
    titles = pass_titles()
    today = time.strftime("%Y-%m-%d")
    fails = 0
    for p in people:
        email, name = p["email"].lower(), p.get("name") or "?"
        g = {x.split(":")[0] for x in p.get("apps", [])}
        has = [k for k in ("jf", "music") if k in g and (k != "jf" or js.desired(p))]
        before = set(seen.get(h(email), []))
        done = set(before) | (set(has) if first else set())
        for k in has:
            label, url = (("Jellyfin", "https://media.example.com") if k == "jf"
                          else ("Music Navidrome", "https://music.example.com"))
            prefix = f"{label} - {name} ("
            if ONLY != email and (first or k in before or ONLY):
                continue           # had it before this job existed, already handled, or not the --person asked for
            have = next((t for t in titles if t.startswith(prefix)), None)
            if DRY:
                say(f"{name}: would {'re-apply the saved' if have else 'make a'} {label} app password (dry run)")
                continue
            try:
                # a saved one (an earlier run stored it, then the app step failed) is re-applied, never replaced
                pw = read_password(have) if have else new_password(f"{prefix}{today})", email, url)
                res, ok = (jellyfin if k == "jf" else navidrome)(p, pw)
                say(f"{name}: {label} {res}")
            except Exception as ex:  # noqa: BLE001  one person failing never stops the others
                ok = False
                say(f"{name}: {label} FAILED {type(ex).__name__}: {str(ex)[:80]}")
            if ok:
                done.add(k)
            else:
                fails += 1         # not recorded: the next people.json change (or --person) tries again
        seen[h(email)] = sorted(done)
    if first and not DRY:
        say(f"first run: {len(people)} people recorded as they are; only grants added from now on get a password")
    if not DRY and not fails:
        st["people_sha"] = digest
    if not DRY:
        STATE.write_text(json.dumps(st))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
