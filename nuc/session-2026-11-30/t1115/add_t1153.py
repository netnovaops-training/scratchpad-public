#!/usr/bin/env python3
"""add_t1153.py - file T1153 (Pi app ports on the LAN) under the NOW FIRST exposure section. 2026-11-30.
Refuses if T1153 exists or the T1152 block is missing. Caller backs up first. No secrets.
OUTCOME: written 2026-11-30; see session README.
"""
import re
import sys

PATH = "/home/user/nuc-homelab/TODO-ALL.md"
text = open(PATH, encoding="utf-8").read()
if re.search(r"\*\*T1153\*\*", text):
    sys.exit("T1153 already used; nothing written")
anchor = "  Do: pick age or rclone crypt;"
i = text.find(anchor)
if i < 0:
    sys.exit("T1152 block not found; nothing written")
j = text.find("\n", i) + 1
item = ("- [ ] **T1153** [P1][1h][security][necessary][medium][rec] Pi app ports off the LAN: 111, 1143 (ssh), "
        "3000, 3002, 4533, 5678, 8010, 8080, 8081, 8093, 9100 on 192.168.1.69\n"
        "  Where: Pi docker compose files (~/Jasons-Site, ~/alex?), NUC Caddyfile upstreams to 192.168.1.69\n"
        "  Found: (2026-11-30) ss on the Pi after the NUC and PC LAN ports closed (T1115). No firewall active on the Pi.\n"
        "  Do: same recipe as T1115: status_all.sh before; move NUC Caddy upstreams to 100.64.0.11 or loopback; "
        "rebind; ufw on the Pi (Jason sudo); status diff empty; LAN scan closed.\n")
text = text[:j] + item + text[j:]
open(PATH, "w", encoding="utf-8").write(text)
print("added T1153")
