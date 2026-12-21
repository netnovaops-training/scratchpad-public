# LIVE (2026-12-02, Jason: Danilo "gets live TV too"): jf_users_general.py with Live TV ON (watch only; no Live TV management, no Private).
# links to them (it matches an existing user by name) instead of creating one with Jellyfin's default policy
# (all libraries + Live TV) -- the SSO plugin enforces Roles but did not apply folders/Live TV (tested 12-02).
# Policy: regular user, General + Private only, no Live TV / IPTV, no channels, no deleting, no managing
# collections/subtitles/lyrics, no public sharing, no remote control of others, never admin.
# argv: create|fix|delete NAME...   (fix = apply the policy to an existing user). Uses the temp admin key.
import json, sys, urllib.request, secrets
K = open("/home/user/sandbox/t-invite/out/jf-key").read().strip()
B = "http://127.0.0.1:8096"
GENERAL, PRIVATE = "60d23ebc1a47ad938e1dc7bda591ffb4", "9ac817b6650b8ddcde56a5837d626973"
def call(method, path, body=None):
    r = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Authorization": f'MediaBrowser Token="{K}"', "Content-Type": "application/json"})
    with urllib.request.urlopen(r) as resp:
        t = resp.read()
        return json.loads(t) if t else None
def user(name):
    return next((u for u in call("GET", "/Users") if u["Name"] == name), None)
def fix(u):
    p = dict(u["Policy"])
    p.update(IsAdministrator=False, EnableAllFolders=False, EnabledFolders=[GENERAL],
             EnableLiveTvAccess=True, EnableLiveTvManagement=False, EnableAllChannels=False, EnabledChannels=[],
             EnableContentDeletion=False, EnableContentDeletionFromFolders=[], EnableCollectionManagement=False,
             EnableSubtitleManagement=False, EnableLyricManagement=False, EnablePublicSharing=False,
             EnableRemoteControlOfOtherUsers=False, EnableSharedDeviceControl=False, IsHidden=True)
    call("POST", f"/Users/{u['Id']}/Policy", p)
    q = user(u["Name"])["Policy"]
    print(u["Name"], "admin", q["IsAdministrator"], "folders", q["EnableAllFolders"], len(q["EnabledFolders"]),
          "liveTV", q["EnableLiveTvAccess"], "delete", q["EnableContentDeletion"])
mode, names = sys.argv[1], sys.argv[2:]
for n in names:
    u = user(n)
    if mode == "create":
        if not u:
            u = call("POST", "/Users/New", {"Name": n, "Password": secrets.token_urlsafe(24)})
        fix(u)
    elif mode == "fix":
        fix(u)
    elif mode == "delete" and u:
        call("DELETE", f"/Users/{u['Id']}"); print("deleted", n)
