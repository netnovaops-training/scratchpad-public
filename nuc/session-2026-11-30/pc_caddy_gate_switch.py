"""pc_caddy_gate_switch.py - T1114: point the PC Caddy's 53 forward_auth calls at the NUC tailnet gate.

Reads the backup D:/archive/2026-11-30/PC-Caddyfile.before-t1114, writes the live PC Caddyfile with:
  - nuc_gate snippet without the TLS transport (the new door is plain http inside Tailscale)
  - every `forward_auth https://192.168.1.86 {` -> `forward_auth http://100.64.0.10:8549 {`
The caller validates, reloads and compares route statuses (rolls back if a gated route opens).
OUTCOME 2026-11-30: first attempt opened routes because the NUC site was host-named (empty 200 on unmatched
host); fixed on the NUC side (catch-all `http://:8549`), then this script was rerun.
"""
import pathlib
import sys

SRC = pathlib.Path(r"D:\archive\2026-11-30\PC-Caddyfile.before-t1114")
DST = pathlib.Path(r"C:\Jasons New Site\www\ai-stack\web\Caddyfile")

s = SRC.read_text(encoding="utf-8")
old_snip = """(nuc_gate) {
	header_up Host example.org
	header_up X-Forwarded-Host {http.request.hostport}
	transport http {
		tls_server_name example.org
	}
}"""
new_snip = """# T1114 (2026-11-30): the NUC's 443 (haproxy + old DDNS names) is retired. The /verify door is now
# http://100.64.0.10:8549 (Caddyfile.nuc, tailnet IP only, answers only this PC's tailnet IP 100.64.0.13,
# catch-all host so an unmatched Host can never read as an empty-200 "allowed"). Plain http is fine: the hop
# runs inside Tailscale's WireGuard tunnel. Backup D:\\archive\\2026-11-30\\PC-Caddyfile.before-t1114.
# OUTCOME: route statuses compared before/after from this PC (T1114 Review in the NUC TODO-ALL.md).
(nuc_gate) {
	header_up Host example.org
	header_up X-Forwarded-Host {http.request.hostport}
}"""
if s.count(old_snip) != 1:
    sys.exit("nuc_gate snippet not found exactly once; nothing written")
s = s.replace(old_snip, new_snip)
n = s.count("forward_auth https://192.168.1.86 {")
s = s.replace("forward_auth https://192.168.1.86 {", "forward_auth http://100.64.0.10:8549 {")
DST.write_text(s, encoding="utf-8", newline="\n")
print(f"written; forward_auth switched: {n}")
