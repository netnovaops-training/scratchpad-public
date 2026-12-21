"""Let Caddy reach Drop (intake) again (2026-12-08). Port is 127.0.0.1:8100, so docker-proxy delivers Caddy's
requests from the bridge gateway 172.18.0.1 (only host processes can use that path = same trust as 127.0.0.1).
Abyss already allows its default gateway automatically (abyss/app.py _default_gateway)."""
import sys
p = sys.argv[1]; s = open(p).read()
old = "      - INTAKE_ALLOWED_PEERS=${INTAKE_ALLOWED_PEERS:-127.0.0.1,192.168.1.86,192.168.1.100,auth-nuc,download-scan}\n"
new = ("      # 2026-12-08: 172.18.0.1 = docker-proxy for the loopback-only port 8100 (Caddy's path now); Drop said\n"
       "      # \"not allowed from this address\" to every page. Only host processes reach it (port bound to 127.0.0.1).\n"
       "      - INTAKE_ALLOWED_PEERS=${INTAKE_ALLOWED_PEERS:-127.0.0.1,172.18.0.1,192.168.1.86,192.168.1.100,auth-nuc,download-scan}\n"
       "      - INTAKE_EDGE_PEERS=${INTAKE_EDGE_PEERS:-127.0.0.1,172.18.0.1,192.168.1.86}\n")
if s.count(old) != 1 or "INTAKE_EDGE_PEERS" in s:
    sys.exit("pattern not found once (or EDGE already set)")
open(p, "w").write(s.replace(old, new)); print("patched")
