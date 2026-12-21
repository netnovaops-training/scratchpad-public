# LIVE (2026-12-03, Jason: "Turn off Media for everyone but me"): every Jellyfin user that is NOT an administrator
# gets IsDisabled=true (reversible: argv "enable" turns them back on) and their signed-in devices are logged out.
# Admins (Jason) untouched. Before-state saved to out/jf-lockdown-before.json.
import json, sys, urllib.request
K = open("/home/user/sandbox/t-invite/out/jf-key").read().strip(); B = "http://127.0.0.1:8096"
def call(m, p, body=None):
    r = urllib.request.Request(B + p, method=m, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Authorization": f"MediaBrowser Token=\"{K}\"", "Content-Type": "application/json"})
    with urllib.request.urlopen(r) as resp:
        t = resp.read(); return json.loads(t) if t else None
mode = sys.argv[1] if len(sys.argv) > 1 else "disable"
users = call("GET", "/Users")
if mode == "disable":
    json.dump([{"Id": u["Id"], "Name": u["Name"], "IsDisabled": u["Policy"]["IsDisabled"], "Admin": u["Policy"]["IsAdministrator"]} for u in users],
              open("/home/user/sandbox/t-invite/out/jf-lockdown-before.json", "w"), indent=1)
devs = call("GET", "/Devices")["Items"]
for u in users:
    p = u["Policy"]
    if p["IsAdministrator"]:
        print("keep (admin):", u["Name"][:3] + "..."); continue
    p["IsDisabled"] = (mode == "disable"); call("POST", f"/Users/{u['Id']}/Policy", p)
    n = 0
    if mode == "disable":
        for d in devs:
            if d.get("LastUserId") == u["Id"]:
                call("DELETE", f"/Devices?id={d['Id']}"); n += 1
    print(("disabled" if mode == "disable" else "enabled"), u["Name"][:3] + "...", "devices logged out", n)
