#!/usr/bin/env python3
"""jellyfin_sync.py - Jellyfin access from admin/people (2026-12-17, video access design).

Jason 12-17: everyone with Jellyfin sees General; "LGBT videos" adds Private (and the Novashare private shelf);
"FWB (rec)" adds Recordings; "(live)" adds Live TV; "Allow webcam footage" adds Webcam (off for everyone by default).
One session per person (no account sharing). Jason (unrestricted admin) is never touched.

WHERE ACCESS IS ENFORCED: Jellyfin's SSO-Auth plugin (provider "household", RoleClaim=email) re-applies folder and
Live TV access from its Roles / FolderRoleMappings / LiveTvRoles on every sign-in, so this job writes THAT config
(through the Jellyfin API, no file edits), then also sets the policy of users that already exist (folders, Live TV,
MaxActiveSessions=1) so a change applies before their next sign-in. A person who loses Jellyfin is dropped from Roles
(cannot sign in) and their existing user is disabled, never deleted.

Source: ~/nuc-homelab/auth-data/people.json grants jf, jf_lgbt, jf_fwb, jf_live, jf_webcam (a ":view" suffix counts).
Writes ~/jf-sync/private.json {emails: [...jf_lgbt]} for Novashare (dropconfig.refresh_private).
Run: ~/bin/pass run --env-file ~/jf-sync/jf.refs -- python3 jellyfin_sync.py [--dry-run]
Cron: every 5 min (no-op unless people.json changed) + 03:30 with --force (full reconcile). Lock: one run at a time.
Logs: one line per person id (name), never emails or the key.
"""
import fcntl, hashlib, json, os, pathlib, sys, time, urllib.request

PEOPLE = pathlib.Path(os.environ.get("JF_PEOPLE", "/home/user/nuc-homelab/auth-data/people.json"))
STATE = pathlib.Path(os.environ.get("JF_STATE", "/home/user/jf-sync"))
BASE = os.environ.get("JF_URL", "http://127.0.0.1:8096")
PROVIDER = "household"
LIB = {"General": "general", "Private": "lgbt", "Recordings": "fwb", "Webcam": "webcam"}


def say(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 headers={"Authorization": f'MediaBrowser Token="{os.environ["JELLYFIN_API_KEY"]}"',
                                          "Content-Type": "application/json"},
                                 data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def grants(person):
    return {g.split(":")[0] for g in person.get("apps", [])}


def desired(person):
    """None = no Jellyfin. Else (folder names, live). Pure."""
    if person.get("apps_unrestricted"):
        return None                       # Jason: admin, handled by AdminRoles, never written
    g = grants(person)
    if "jf" not in g:
        return None
    folders = ["General"] + (["Private"] if "jf_lgbt" in g else []) + (["Recordings"] if "jf_fwb" in g else []) \
        + (["Webcam"] if "jf_webcam" in g else [])
    return folders, "jf_live" in g


def main():
    dry = "--dry-run" in sys.argv
    force = "--force" in sys.argv or dry
    STATE.mkdir(parents=True, exist_ok=True)
    lock = open(STATE / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        say("another run is busy; it will pick up the newest people.json"); return 0
    raw = PEOPLE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    last = STATE / ".last"
    if not force and last.exists() and last.read_text() == digest:
        return 0
    people = json.loads(raw)
    admin = [p["email"].lower() for p in people if p.get("apps_unrestricted")]
    want = {p["email"].lower(): (p.get("name") or "?", desired(p)) for p in people}
    on = {e: v for e, v in want.items() if v[1]}

    # Novashare private list first (independent of Jellyfin being up)
    priv = sorted(e for e, (_, d) in on.items() if "Private" in d[0])
    if not dry:
        tmp = STATE / "private.json.tmp"
        tmp.write_text(json.dumps({"emails": priv}))
        tmp.replace(STATE / "private.json")

    libs = {l["Name"]: l["ItemId"] for l in api("GET", "/Library/VirtualFolders")}
    missing = [n for n in LIB if n not in libs]
    if missing:
        say(f"ABORT: Jellyfin libraries missing {missing}; nothing changed"); return 1

    plugin = next(p for p in api("GET", "/Plugins") if p["Name"].lower().startswith("sso"))
    cfg = api("GET", f"/Plugins/{plugin['Id']}/Configuration")
    prov = cfg["OidConfigs"][PROVIDER]
    new_roles = admin + sorted(on)
    new_maps = [{"Role": e, "Folders": [libs[f] for f in d[0]]} for e, (_, d) in sorted(on.items())]
    new_live = admin + sorted(e for e, (_, d) in on.items() if d[1])
    changed = (prov.get("Roles") != new_roles or prov.get("FolderRoleMapping") != new_maps
               or prov.get("LiveTvRoles") != new_live or prov.get("EnabledFolders") != [libs["General"]])
    if changed:
        dropped = [r for r in prov.get("Roles", []) if r not in new_roles]
        say(f"sso roles {len(prov.get('Roles', []))} -> {len(new_roles)} (dropped {len(dropped)} not in admin/people); "
            f"default folders -> General only")
        prov.update({"Roles": new_roles, "FolderRoleMapping": new_maps, "LiveTvRoles": new_live,
                     "EnabledFolders": [libs["General"]], "EnableAllFolders": False,
                     "EnableFolderRoles": True, "EnableLiveTvRoles": True})
        if not dry:
            api("POST", f"/Plugins/{plugin['Id']}/Configuration", cfg)

    fails = 0
    for u in api("GET", "/Users"):
        e = u["Name"].lower()
        if e in admin or u["Policy"].get("IsAdministrator"):
            continue
        name, d = want.get(e, ("(not in admin/people)", None))
        pol = dict(u["Policy"])
        if d:
            pol.update({"IsAdministrator": False, "IsDisabled": False, "EnableAllFolders": False,
                        "EnabledFolders": [libs[f] for f in d[0]], "EnableLiveTvAccess": d[1], "MaxActiveSessions": 1})
            what = "+".join(d[0]) + (" +live" if d[1] else "")
        else:
            pol.update({"IsDisabled": True})
            what = "disabled"
        if pol == u["Policy"]:
            continue
        try:
            if not dry:
                api("POST", f"/Users/{u['Id']}/Policy", pol)
            say(f"user {name}: {what}{' (dry run)' if dry else ''}")
        except Exception as ex:  # noqa: BLE001  one user failing never stops the others
            fails += 1
            say(f"user {name}: FAILED {type(ex).__name__}")
    for e, (name, d) in sorted(on.items()):
        say(f"plan {name}: " + "+".join(d[0]) + (" +live" if d[1] else "") + (" (dry run)" if dry else ""))
    if not dry and not fails:
        last.write_text(digest)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
