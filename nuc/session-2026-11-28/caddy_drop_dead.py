#!/usr/bin/env python3
"""caddy_drop_dead.py - remove dead Caddy sites and disabled config (Jason 2026-11-28: "remove non working caddy
files: no image, broken for a long time, or force unnecessary redirects").

Removed (audit: caddy_site_audit.py, 2026-11-28):
  files  upstream 192.168.1.86:8099 down; FileBrowser not running (known since T0420)
  tor    upstream 127.0.0.1:3011 down; the Tor Browser desktop runs only under compose profile "downloads" (off)
  gym    only a 302 to /home, no app behind it
  for each: the (site_X) snippet, its old-name block and its .com block.
Also removed: every line commented out with a tag (#TRIM, #TRIM1104, #TRIM-PHOTOS, #KUMA-OFF): disabled config.
The full old file is in ~/archive/<date>/Caddyfile.nuc.before-drop-dead. Usage: caddy_drop_dead.py <in> <out>
"""
import re, sys
DEAD = ["files", "tor", "gym"]
s = open(sys.argv[1], encoding="utf-8").read()
n0 = s.count("\n")
for d in DEAD:
    for pat in (rf"^\(site_{d}\) \{{\n.*?^\}}\n",
                rf"^{d}\.example\.duckdns\.org:8543 \{{\n.*?^\}}\n",
                rf"^http://{d}\.example\.com:8545 \{{\n.*?^\}}\n"):
        s, k = re.subn(pat, "", s, count=1, flags=re.M | re.S)
        assert k == 1, (d, pat)
lines = [l for l in s.split("\n") if not re.match(r"^#(TRIM|TRIM1104|TRIM-PHOTOS|KUMA-OFF)\b", l)]
s = "\n".join(lines)
open(sys.argv[2], "w", encoding="utf-8").write(s)
print(f"lines {n0} -> {s.count(chr(10))}")
