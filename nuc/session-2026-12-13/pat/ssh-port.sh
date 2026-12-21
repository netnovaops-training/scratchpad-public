#!/bin/bash
# 2026-12-13 (Jason): undo/redo for Ms Pat Pi SSH port 850 (ticket P1-OPS-ms-pat-pi-ssh-850-tailscale).
# Installed as /usr/local/sbin/ssh-port on her Pi. Like our .bak pattern:
#   sudo ssh-port undo  -> back to port 22 (Tailscale + home network), 05-port.conf kept as .bak
#   sudo ssh-port redo  -> back to port 850, Tailscale only (the normal state)
#   sudo ssh-port show  -> which port is live
# Checks the config with sshd -t before restarting; restores the old file if the check fails.
# Tested 2026-12-13: undo -> port 22 login worked; redo -> port 850 login worked.
set -euo pipefail
C=/etc/ssh/sshd_config.d/05-port.conf
LAN="192.168.1.0/16 10.0.0.0/8 172.16.0.0/12"
restart() { sshd -t || { echo "config check failed, restoring"; "$@"; sshd -t; }; systemctl daemon-reload; systemctl restart ssh.socket ssh.service; }
case "${1:-show}" in
  undo)
    [ -f "$C" ] && mv "$C" "$C.bak"
    for n in $LAN; do ufw allow from "$n" to any port 22 proto tcp >/dev/null; done
    restart mv "$C.bak" "$C"; echo "SSH back on port 22 (Tailscale + home network). Redo: sudo ssh-port redo" ;;
  redo)
    [ -f "$C.bak" ] && mv "$C.bak" "$C"
    [ -f "$C" ] || printf '# 2026-12-13 (Jason): SSH only on 850, Tailscale only.\nPort 850\n' > "$C"
    for n in $LAN; do ufw delete allow from "$n" to any port 22 proto tcp >/dev/null 2>&1 || true; done
    restart mv "$C" "$C.bak"; echo "SSH on port 850 (Tailscale only)" ;;
  show) ss -ltnH | awk '{print $4}' | grep -E ':(22|850)$' ;;
  *) echo "use: ssh-port undo|redo|show"; exit 2 ;;
esac
