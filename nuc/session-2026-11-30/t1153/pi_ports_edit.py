#!/usr/bin/env python3
"""pi_ports_edit.py add-ts|drop-lan - move the Pi's published app ports from the LAN to Tailscale (T1153, 2026-12-01).

Jason 12-01: "do T1153" (close the Pi's LAN ports like the NUC and PC). Files: ~/stack/compose.yml,
compose-download.yml, compose-music.yml (project "alex").
add-ts:   next to every `- "192.168.1.69:...` port line add the same port on 100.64.0.11 (nothing removed),
          and set n8n's N8N_SSO_TRUSTED_PROXY to the NUC's tailnet address (the NUC Caddy now comes from there;
          the hook in n8n-hooks/sso-forward-auth.js compares the socket address exactly).
drop-lan: remove the `192.168.1.69:` port lines.
Boot order: docker.service waits for tailscale0 (drop-in wait-tailscale.conf), so tailnet binds do not fail at boot.
The caller backs the files up first and checks `docker compose config -q`.
OUTCOME: see T1153 Review in TODO-ALL.md.
"""
import re
import sys

FILES = ["/home/user/stack/compose.yml", "/home/user/stack/compose-download.yml",
         "/home/user/stack/compose-music.yml"]
LAN, TS = "192.168.1.69:", "100.64.0.11:"
port_line = re.compile(r'^(\s*)- "192\.168\.86\.69:(\d+(?:-\d+)?:\d+(?:-\d+)?)"(.*)$')
mode = sys.argv[1]
total = 0
for path in FILES:
    lines = open(path, encoding="utf-8").read().split("\n")
    out = []
    for line in lines:
        m = port_line.match(line)
        if m and mode == "add-ts":
            out.append(line)
            out.append(f'{m.group(1)}- "{TS}{m.group(2)}"   # T1153 (2026-12-01): tailnet; LAN line goes next')
            total += 1
            continue
        if m and mode == "drop-lan":
            total += 1
            continue
        if mode == "add-ts" and line.strip() == "- N8N_SSO_TRUSTED_PROXY=192.168.1.86":
            line = line.replace("192.168.1.86", "100.64.0.10") + "   # T1153: NUC Caddy over Tailscale"
            total += 100
        out.append(line)
    open(path, "w", encoding="utf-8").write("\n".join(out))
want = 109 if mode == "add-ts" else 9
print(f"{mode}: count {total} (want {want})")
if total != want:
    sys.exit("UNEXPECTED COUNT: check the files (backups in ~/archive/2026-12-01)")
