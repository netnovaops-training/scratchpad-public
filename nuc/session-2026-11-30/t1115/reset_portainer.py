"""reset_portainer.py - reset the PC Portainer admin password straight into Proton Pass (T1111, 2026-12-01).

Jason could not log in to the PC Portainer to change the NUC environment address. Official Portainer method:
stop the container, run portainer/helper-reset-password against its data volume, start it again. The helper
prints a new random password; this script reads it from the pipe and stores it in Pass (vault "Passwords",
title "Portainer (PC) - admin", hidden field "Password") without ever printing or writing it. Output: user name,
password length, Pass result only.
Run on the PC: python -I reset_portainer.py
OUTCOME: see T1111 Review in TODO-ALL.md.
"""
import json
import os
import re
import subprocess
import sys

VOL = "ai-stack_portainer_data"
run = lambda *a, **k: subprocess.run(list(a), capture_output=True, text=True, **k)

subprocess.run(["docker", "stop", "portainer"], capture_output=True, check=True)
try:
    r = run("docker", "run", "--rm", "-v", f"{VOL}:/data", "portainer/helper-reset-password")
finally:
    subprocess.run(["docker", "start", "portainer"], capture_output=True)
out = (r.stdout or "") + (r.stderr or "")
m = re.search(r"login:\s*(\S+)\s*$", out, re.M)
u = re.search(r"for user:\s*(\S+)", out)
if not m:
    sys.exit("helper gave no password line; rc %s; nothing stored" % r.returncode)
pw = m.group(1)
tpl = {"title": "Portainer (PC) - admin",
       "note": "PC Portainer (https://portainer ... ai-stack). Reset 2026-12-01 by reset_portainer.py (T1111).",
       "sections": [{"section_name": "Login", "fields": [
           {"field_name": "Username", "field_type": "text", "value": u.group(1) if u else "admin"},
           {"field_name": "Password", "field_type": "hidden", "value": pw}]}]}
p = subprocess.run(["pass-cli", "item", "create", "custom", "--from-template", "-", "--vault-name", "Passwords"],
                   input=json.dumps(tpl), capture_output=True, text=True,
                   env={**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"})
n = len(pw)
pw = tpl = None
print("user", u.group(1) if u else "?", "| password length", n, "| pass rc", p.returncode, "|",
      (p.stderr or "").strip()[:150])
