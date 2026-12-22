"""jellyfin_remove_alex.py (2026-12-21, Jason: delete Alex's Jellyfin account + "Shared - Alex" library, KEEP NAS files).
Removing a Jellyfin library only drops its database entries; the media folder is never touched.
Saves the user record + library record to ~/archive/2026-12-21/ first. Default = dry run; --do to delete.
Run: ~/bin/pass run --env-file ~/nuc-homelab/.env -- python3 jellyfin_remove_alex.py [--do]"""
import json, os, sys, urllib.parse, urllib.request
K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"
ARCH = os.path.expanduser("~/archive/2026-12-21")
def call(method, path):
    r = urllib.request.Request(J + path, method=method, headers={"Authorization": f'MediaBrowser Token="{K}"'})
    with urllib.request.urlopen(r, timeout=60) as f:
        b = f.read(); return json.loads(b) if b else None
users = [u for u in call("GET", "/Users") if u["Name"].lower().startswith("alex")]
libs = [v for v in call("GET", "/Library/VirtualFolders") if v["Name"] == "Shared - Alex"]
print("users:", [u["Name"] for u in users], "libraries:", [(v["Name"], v["Locations"]) for v in libs])
if len(users) > 1 or len(libs) != 1:   # 12-21: Alex never had an account (SSO users are e-mails); library only
    sys.exit("expected at most 1 user and exactly 1 library; nothing done")
os.makedirs(ARCH, exist_ok=True)
json.dump({"user": users[0] if users else None, "library": libs[0]}, open(f"{ARCH}/jellyfin-alex-before-delete.json", "w"), indent=1)
if "--do" not in sys.argv:
    sys.exit("dry run: saved record, nothing deleted")
if users:
    call("DELETE", f"/Users/{users[0]['Id']}")
call("DELETE", "/Library/VirtualFolders?" + urllib.parse.urlencode({"name": libs[0]["Name"], "refreshLibrary": "false"}))
left_u = [u["Name"] for u in call("GET", "/Users") if u["Name"].lower().startswith("alex")]
left_l = [v["Name"] for v in call("GET", "/Library/VirtualFolders") if v["Name"] == "Shared - Alex"]
print("after: users", left_u, "libraries", left_l)
