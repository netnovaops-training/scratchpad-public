#!/bin/bash
# Pi: port 4533 (Navidrome) reachable only from the NUC Caddy (and the Pi itself), then let Navidrome trust the
# docker-proxy address 172.18.0.1 for the X-Auth-Email sign-in header (2026-12-08). Same pattern as sharedrive-fw.
# Rollback: sudo systemctl disable --now navidrome-fw; restore compose-music.yml.bak-sso2-20261208; recreate navidrome.
set -eu
sudo -n mkdir -p /etc/navidrome-fw
sudo -n tee /etc/navidrome-fw/fw.nft >/dev/null <<'NFT'
# navidrome-fw (2026-12-08): 4533 only from the NUC (Caddy, music.example.com) and the Pi itself.
# Needed because docker-proxy hides the caller (Navidrome sees 172.18.0.1) and Navidrome trusts that address
# for the sign-in header; without this table any Tailscale device could fake the header.
table inet navidrome_fw
delete table inet navidrome_fw
table inet navidrome_fw {
	chain input {
		type filter hook input priority filter - 5; policy accept;
		tcp dport 4533 ip saddr { 100.64.0.10, 100.64.0.11, 127.0.0.1 } accept
		tcp dport 4533 counter drop
	}
}
NFT
sudo -n tee /etc/systemd/system/navidrome-fw.service >/dev/null <<'UNIT'
[Unit]
Description=navidrome firewall table (port 4533 NUC-only, so the 172.18.0.1 header trust is safe)
After=nftables.service
Before=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/navidrome-fw/fw.nft
ExecStop=/usr/sbin/nft delete table inet navidrome_fw

[Install]
WantedBy=multi-user.target
UNIT
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now navidrome-fw.service
sudo -n nft list table inet navidrome_fw | grep -E "dport"
