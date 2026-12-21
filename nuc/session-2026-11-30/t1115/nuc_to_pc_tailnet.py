#!/usr/bin/env python3
"""nuc_to_pc_tailnet.py CADDY_IN CADDY_OUT - NUC talks to the PC over Tailscale, not the LAN (T1115 PC side, 2026-11-30).

Jason 11-30: close the PC's LAN ports too (Tailscale is always on, "baked into my VPN config"). Before the PC
firewall blocks the LAN, everything on the NUC that calls the PC's LAN address moves to its tailnet address:
- Caddy: 35 `reverse_proxy https://192.168.1.100 {` -> `https://100.64.0.13` (TLS name and skip-verify stay;
  tested 11-30: same 200 through either address). The PC /verify gate also accepts 100.64.0.13.
- Prometheus (~/nuc-homelab/metrics-stack/prometheus.yml): targets 192.168.1.100:9182 and :8033 -> tailnet.
Writes CADDY_OUT (caller validates with caddy_apply.sh) and edits prometheus.yml in place (caller backs it up).
OUTCOME: see T1115 Review in TODO-ALL.md.
"""
import sys

PC_LAN, PC_TS = "192.168.1.100", "100.64.0.13"
src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8").read()
a = f"reverse_proxy https://{PC_LAN} {{"
n = t.count(a)
if n != 35:
    sys.exit(f"found {n} PC upstreams, expected 35; nothing written")
t = t.replace(a, f"reverse_proxy https://{PC_TS} {{")
g = f"\t\tremote_ip {PC_LAN}/32\n"
if t.count(g) != 1:
    sys.exit("PC gate remote_ip line not found once; nothing written")
t = t.replace(g, f"\t\tremote_ip {PC_LAN}/32 {PC_TS}/32\n")
open(dst, "w", encoding="utf-8").write(t)

P = "/home/user/nuc-homelab/metrics-stack/prometheus.yml"
p = open(P, encoding="utf-8").read()
m = p.count(f'"{PC_LAN}:9182"') + p.count(f'"{PC_LAN}:8033"')
if m != 2:
    sys.exit(f"prometheus: found {m} PC targets, expected 2; Caddy file written, prometheus untouched")
p = p.replace(f'"{PC_LAN}:9182"', f'"{PC_TS}:9182"').replace(f'"{PC_LAN}:8033"', f'"{PC_TS}:8033"')
open(P, "w", encoding="utf-8").write(p)
print(f"caddy: {n} upstreams + gate; prometheus: 2 targets -> {PC_TS}")
