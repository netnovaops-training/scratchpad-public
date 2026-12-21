#!/usr/bin/env python3
"""nuc_to_pi_tailnet.py CADDY_IN CADDY_OUT - NUC talks to the Pi over Tailscale, not the LAN (T1153, 2026-12-01).

Before the Pi's LAN binds go, everything on the NUC that calls 192.168.1.69 moves to 100.64.0.11:
- Caddy: every `192.168.1.69:<port>` upstream (navidrome, n8n, kuma, ntfy, metube, firefox, qbittorrent).
- Prometheus job pi: 192.168.1.69:9100.
- docker-compose.yml intake QBIT_URL default.
Writes CADDY_OUT (caller validates with caddy_apply.sh); edits prometheus.yml and docker-compose.yml in place
(caller backs them up). Exits without writing Caddy if the count is not the expected 15.
OUTCOME: see T1153 Review in TODO-ALL.md.
"""
import re
import sys

PI_LAN, PI_TS = "192.168.1.69", "100.64.0.11"
src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8").read()
t, n = re.subn(rf"(?<![\d.]){re.escape(PI_LAN)}:(\d+)", rf"{PI_TS}:\1", t)
if n != 15:
    sys.exit(f"caddy: {n} Pi upstreams, expected 15; nothing written")
open(dst, "w", encoding="utf-8").write(t)
for path, old in (("/home/user/nuc-homelab/metrics-stack/prometheus.yml", f'"{PI_LAN}:9100"'),
                  ("/home/user/nuc-homelab/docker-compose.yml", f"QBIT_URL=http://{PI_LAN}:8080")):
    s = open(path, encoding="utf-8").read()
    if s.count(old) != 1:
        sys.exit(f"{path}: '{old}' not found once; stopped")
    open(path, "w", encoding="utf-8").write(s.replace(old, old.replace(PI_LAN, PI_TS)))
print(f"caddy {n} upstreams, prometheus pi target, intake QBIT_URL -> {PI_TS}")
