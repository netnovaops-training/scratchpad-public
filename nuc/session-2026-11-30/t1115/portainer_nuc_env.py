"""portainer_nuc_env.py [--apply] - point the PC Portainer's NUC environment at the tailnet agent (T1111, 2026-12-01).

The NUC portainer-agent now listens only on 100.64.0.10:9001 (LAN bind removed 11-30). Portainer has no published
port; it is reached on the Docker network ai-stack_default, so the API call runs inside the `watchdog` container
(python3, same network) with the login sent on stdin (never on a command line, never printed).
Login: Pass "Passwords" / "Portainer (PC) - admin" (made by reset_portainer.py).
Without --apply: lists environments (name, URL) only. With --apply: every env whose URL has 192.168.1.86:9001
gets tcp://100.64.0.10:9001.
OUTCOME: see T1111 Review in TODO-ALL.md.
"""
import json
import os
import subprocess
import sys

env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}
get = lambda f: subprocess.run(["pass-cli", "item", "view", "--vault-name", "Passwords", "--item-title",
                                "Portainer (PC) - admin", "--field", f], capture_output=True, text=True,
                               env=env).stdout.strip()
INNER = r'''
import json, sys, urllib.request as u
d = json.loads(sys.stdin.read()); B = "http://portainer:9000/api"
def call(m, p, body=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = u.Request(B + p, data=json.dumps(body).encode() if body is not None else None, headers=h, method=m)
    return json.load(u.urlopen(r, timeout=20))
tok = call("POST", "/auth", {"username": d["u"], "password": d["p"]})["jwt"]
for e in call("GET", "/endpoints", tok=tok):
    url = e.get("URL", "")
    msg = ""
    if d["apply"] and "192.168.1.86:9001" in url:
        call("PUT", "/endpoints/%d" % e["Id"], {"URL": "tcp://100.64.0.10:9001"}, tok)
        msg = " -> tcp://100.64.0.10:9001"
    print(e["Id"], e["Name"], url, msg)
'''
payload = json.dumps({"u": get("Username"), "p": get("Password"), "apply": "--apply" in sys.argv})
r = subprocess.run(["docker", "exec", "-i", "watchdog", "python3", "-c", INNER], input=payload,
                   capture_output=True, text=True)
payload = None
print(r.stdout.strip() or ("error: " + r.stderr.strip().splitlines()[-1][:200] if r.stderr else "no output"))
