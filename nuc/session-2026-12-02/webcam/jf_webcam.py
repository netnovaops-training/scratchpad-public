# LIVE (2026-12-02): Jason-only "Webcam" Jellyfin library + Live TV recordings on the NAS. Uses the temporary
# admin key (deleted at the end of the setup). Guests (Matt, Mikey) keep their explicit General + Private list,
# so a new library is invisible to them; checked at the end of this script.
import json
import urllib.parse
import urllib.request

K = open("/home/user/sandbox/t-invite/out/jf-key").read().strip()
B = "http://127.0.0.1:8096"
JASON = "user1@example.com"


def call(method, path, body=None):
    """Jellyfin API call with the temp admin key; returns parsed JSON or None."""
    r = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Authorization": f'MediaBrowser Token="{K}"', "Content-Type": "application/json"})
    with urllib.request.urlopen(r) as resp:
        t = resp.read()
        return json.loads(t) if t else None


libs = {f["Name"]: f for f in call("GET", "/Library/VirtualFolders")}
if "Webcam" not in libs:
    q = urllib.parse.urlencode({"name": "Webcam", "collectionType": "homevideos", "refreshLibrary": "true",
                                "paths": "/media/jason-only/Webcam"})
    call("POST", f"/Library/VirtualFolders?{q}", {"LibraryOptions": {
        "EnableRealtimeMonitor": True, "EnablePhotos": False, "SaveLocalMetadata": False,
        "EnableChapterImageExtraction": False, "EnableTrickplayImageExtraction": False,
        "PathInfos": [{"Path": "/media/jason-only/Webcam"}]}})
    libs = {f["Name"]: f for f in call("GET", "/Library/VirtualFolders")}
wid = libs["Webcam"]["ItemId"].replace("-", "")
for u in call("GET", "/Users"):
    p = u["Policy"]
    if u["Name"] == JASON and wid not in p["EnabledFolders"]:
        p["EnabledFolders"] = p["EnabledFolders"] + [wid]
        call("POST", f"/Users/{u['Id']}/Policy", p)
lt = call("GET", "/System/Configuration/livetv")
lt["RecordingPath"] = "/media/jason-only/Recordings"
call("POST", "/System/Configuration/livetv", lt)
print("webcam library id", wid, "| recordings ->", call("GET", "/System/Configuration/livetv")["RecordingPath"])
for u in call("GET", "/Users"):
    p = u["Policy"]
    print(u["Name"].split("@")[0][:22], "admin", p["IsAdministrator"], "all", p["EnableAllFolders"],
          "webcam", wid in p["EnabledFolders"], "folders", len(p["EnabledFolders"]), "liveTV", p["EnableLiveTvAccess"])
