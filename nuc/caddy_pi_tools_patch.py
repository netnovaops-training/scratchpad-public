#!/usr/bin/env python3
"""caddy_pi_tools_patch.py - SSO subdomains for the Pi's sandbox browser and qBittorrent (T0872, 2026-11-18).

Before: the Drop page linked http://192.168.1.69:3000 and :8080 - plain http, house wifi only, no SSO.
After:  sandbox.home.example.net and torrent.home.example.net, both behind the household
sign-in (forward_auth to 127.0.0.1:8113, same as grab.), proxied to the Pi over the LAN.
  - sandbox: Firefox still asks its own basic-auth login (saved in Pass "Local accounts"); Caddy does not
    hold that secret (no plain-text secrets in the Caddyfile, T0104).
  - torrent: qBittorrent lets 192.168.1.86/32 (this NUC) skip its login (set 11-18 by ~/tools/qbt_fix.py on
    the Pi), so the SSO sign-in is the only login. ReverseProxySupport stays OFF in qBittorrent on purpose: with
    it on, qBittorrent would see the phone's address instead of the NUC's and the bypass would not apply.
Copy-test-swap: writes a candidate, `caddy validate` inside caddy-nuc, then writes the live file IN PLACE
(it is a single-file bind mount, a new inode would not be seen) and reloads. Backup in ~/archive/2026-11-18/.
Idempotent: does nothing if the sandbox block is already there.
"""
import shutil
import subprocess
import sys
from pathlib import Path

LIVE = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
BACKUP = Path.home() / "archive/2026-11-18/Caddyfile.nuc.pre-pi-tools"
ANCHOR = "drop.home.example.net:8543 {"

BLOCK = '''
# ---------------------------------------------------------------------------
#  sandbox. and torrent. -- the Pi's VPN-side tools, behind the household sign-in (T0872, 2026-11-18)
#
#  Both containers run on the Pi inside gluetun's network (all traffic through the VPN) and publish only on
#  the Pi's LAN address, so this NUC is the one way in from outside. Before 11-18 the Drop page linked them as
#  plain http LAN addresses: house wifi only, and each with a login nobody had (qBittorrent made a new
#  temporary password at every restart).
#  sandbox: Firefox (selkies) keeps its own basic-auth login, saved in Pass "Local accounts"; the secret is
#           deliberately NOT in this file.
#  torrent: qBittorrent trusts 192.168.1.86/32 (this NUC) without its own login, so SSO is the only gate.
#           Do NOT turn on qBittorrent's reverse-proxy support: it would then see the phone's address and the
#           NUC bypass would stop applying.
# ---------------------------------------------------------------------------
sandbox.home.example.net:8543 {
	header X-Robots-Tag "noindex, nofollow"
	header -Server

	handle /__sso* {
		reverse_proxy 127.0.0.1:8113 {
			header_up X-Forwarded-Host {host}
		}
	}

	handle {
		forward_auth 127.0.0.1:8113 {
			uri /verify
			copy_headers X-Auth-Email X-Auth-Level
			header_up X-Forwarded-Uri {http.request.orig_uri}
			header_up X-Forwarded-Host {host}
			header_up X-Forwarded-Method {method}
		}
		reverse_proxy 192.168.1.69:3000 {
			import appproxy
			transport http {
				read_timeout 12h
			}
		}
	}
}

torrent.home.example.net:8543 {
	header X-Robots-Tag "noindex, nofollow"
	header -Server

	handle /__sso* {
		reverse_proxy 127.0.0.1:8113 {
			header_up X-Forwarded-Host {host}
		}
	}

	handle {
		forward_auth 127.0.0.1:8113 {
			uri /verify
			copy_headers X-Auth-Email X-Auth-Level
			header_up X-Forwarded-Uri {http.request.orig_uri}
			header_up X-Forwarded-Host {host}
			header_up X-Forwarded-Method {method}
		}
		# .torrent files are small; this only caps abuse.
		request_body {
			max_size 50MB
		}
		reverse_proxy 192.168.1.69:8080 {
			import appproxy
		}
	}
}

'''


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    text = LIVE.read_text()
    if "sandbox.home.example.net:8543" in text:
        print("already patched; nothing to do")
        return
    i = text.find(ANCHOR)
    if i < 0:
        sys.exit("anchor not found; stop")
    # put the new blocks just above the drop. comment header (start of that comment block)
    j = text.rfind("\n# ----", 0, i)
    j = text.rfind("\n# ----", 0, j) if j > 0 else i
    new = text[:j] + "\n" + BLOCK + text[j:]
    cand = Path("/tmp/Caddyfile.candidate")
    cand.write_text(new)
    run("docker", "cp", str(cand), "caddy-nuc:/tmp/Caddyfile.candidate")
    v = run("docker", "exec", "caddy-nuc", "caddy", "validate", "--config", "/tmp/Caddyfile.candidate",
            "--adapter", "caddyfile")
    if v.returncode != 0:
        print(v.stderr[-1500:])
        sys.exit("candidate failed validation; live file untouched")
    print("candidate validates")
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LIVE, BACKUP)
    with open(LIVE, "w") as f:  # in place: keep the inode the container's bind mount points at
        f.write(new)
    r = run("docker", "exec", "caddy-nuc", "caddy", "reload", "--config", "/etc/caddy/Caddyfile",
            "--adapter", "caddyfile")
    if r.returncode != 0:
        with open(LIVE, "w") as f:
            f.write(text)
        print(r.stderr[-1500:])
        sys.exit("reload failed; live file restored")
    print("reloaded; backup at", BACKUP)


if __name__ == "__main__":
    main()
