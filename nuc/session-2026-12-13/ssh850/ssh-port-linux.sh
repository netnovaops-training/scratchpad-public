#!/bin/bash
# 2026-12-13 (Jason, ticket P1-SEC-ssh-port-850-tailscale-only-nuc): SSH port switch with undo, for the Pi 5 and NUC.
# Installed as /usr/local/sbin/ssh-port. The port lives only in /etc/ssh/sshd_config.d/05-port.conf; every change
# keeps the previous file as 05-port.conf.bak and is checked with sshd -t before restart (bad config = old file back).
#   sudo ssh-port both   -> old port + 850 (switch-over, while scripts are tested)
#   sudo ssh-port new    -> 850 only (normal state)
#   sudo ssh-port undo   -> old port only (back to how it was)
#   sudo ssh-port show   -> live SSH ports + the 850 firewall rule
# 850 answers only Tailscale (tailscale0), the home LAN 192.168.1.0/24 and localhost (Jason 12-13: Tailscale + home).
# Firewall rule: nft table inet ssh850, loaded at boot by ssh850-fw.service (made here if missing). No router ports.
# Old port: /etc/ssh/ssh-old-port (Pi 5: 1143), else 22 (NUC).
# v2 12-13 for the NUC: (1) Ubuntu's ssh.socket takes its ports from sshd_config via a generator, so a change needs
# daemon-reload + restart ssh.socket (restarting ssh.service alone keeps listening on the old port); (2) if ufw is
# active its own drop wins over our accept (separate nft tables both have to accept; Pi 5 lanblock lesson), so 850 is
# allowed in ufw too, same sources. Pi 5 (v1, no socket, no ufw) behaves exactly as before.
set -euo pipefail
OLD=${SSH_OLD_PORT:-$(cat /etc/ssh/ssh-old-port 2>/dev/null || echo 22)}
C=/etc/ssh/sshd_config.d/05-port.conf
U=/etc/systemd/system/ssh850-fw.service
fw() { nft -f - <<NFT
table inet ssh850
delete table inet ssh850
table inet ssh850 {
  chain input { type filter hook input priority -10; policy accept;
    tcp dport 850 iifname { "lo", "tailscale0" } accept
    tcp dport 850 ip saddr 192.168.1.0/24 accept
    tcp dport 850 drop
  }
}
NFT
}
boot() { [ -f "$U" ] && return 0
  printf '[Unit]\nDescription=SSH 850 firewall rule (Tailscale + home LAN only)\nAfter=network-pre.target\n[Service]\nType=oneshot\nExecStart=/usr/local/sbin/ssh-port fw\nRemainAfterExit=yes\n[Install]\nWantedBy=multi-user.target\n' > "$U"
  systemctl daemon-reload; systemctl enable ssh850-fw.service; }
ufw850() { command -v ufw >/dev/null && ufw status | grep -q "Status: active" || return 0
  ufw allow in on tailscale0 to any port 850 proto tcp comment "ssh 850 tailscale" >/dev/null
  ufw allow from 192.168.1.0/24 to any port 850 proto tcp comment "ssh 850 home" >/dev/null; echo "ufw: 850 allowed (tailscale0 + home)"; }
restart() { if systemctl is-enabled ssh.socket >/dev/null 2>&1 && systemctl is-active ssh.socket >/dev/null 2>&1; then
    systemctl daemon-reload; systemctl restart ssh.socket; systemctl restart ssh.service 2>/dev/null || true
  else systemctl restart ssh; fi; }
put() { [ -f "$C" ] && cp -p "$C" "$C.bak"; printf '# managed by /usr/local/sbin/ssh-port (%s)\n' "$1" > "$C"; shift
  for p in "$@"; do echo "Port $p" >> "$C"; done
  if ! sshd -t; then echo "config check failed, putting the old file back"
    if [ -f "$C.bak" ]; then cp -p "$C.bak" "$C"; else rm -f -- /etc/ssh/sshd_config.d/05-port.conf; fi; exit 1; fi
  restart; }
case "${1:-show}" in
  fw)   fw ;;
  both) fw; boot; ufw850; put both "$OLD" 850; echo "SSH on $OLD and 850" ;;
  new)  fw; boot; ufw850; put new 850; echo "SSH on 850 only. Undo: sudo ssh-port undo" ;;
  undo) put undo "$OLD"; echo "SSH back on $OLD only. Redo: sudo ssh-port new" ;;
  show) ss -ltnH | awk '{print $4}' | grep -E ":($OLD|850)$" || true; nft list table inet ssh850 2>/dev/null | grep -c "dport 850" | sed 's/^/850 firewall lines: /' ;;
  *) echo "use: ssh-port both|new|undo|show"; exit 2 ;;
esac
