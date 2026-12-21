#!/usr/bin/env bash
# mom-pi-setup.sh (2026-12-03, Jason: Pi 4 for Mom in Vegas, "print share service", reached over Tailscale).
#
# Turns a FRESH Ubuntu Server (64-bit) Pi 4 into Mom's print box:
#   * CUPS print server that shares her printer on HER home network (AirPrint for phones/iPads, Windows/Mac too)
#   * Tailscale so Jason can reach it from anywhere (no router ports opened at Mom's house)
#   * firewall: printing only from her home network, everything else only over Tailscale
#   * key-only SSH, automatic security updates with a 4 AM reboot
#
# Run ONCE on the Pi, at Jason's house, before it ships:   sudo bash mom-pi-setup.sh
# Asks for the Tailscale auth key with hidden input; the key is never written to disk or printed.
# Status: written 2026-12-03, NOT yet run on the real Pi (Jason runs it). Safe to re-run.
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }
ADMIN="${SUDO_USER:?run with sudo from your own user, not as root}"
HOST="${HOST:-mom-print}"

echo "== 1/6 Safety check: SSH key present before passwords get turned off"
AK="/home/$ADMIN/.ssh/authorized_keys"
if [ ! -s "$AK" ]; then
  echo "No SSH key in $AK. Set the public key in Raspberry Pi Imager (or ssh-copy-id) first. Stopping."; exit 1
fi

echo "== 2/6 Name, time zone, updates"
hostnamectl set-hostname "$HOST"
timedatectl set-timezone America/Los_Angeles
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y full-upgrade
apt-get -y install cups cups-browsed avahi-daemon ipp-usb printer-driver-gutenprint hplip \
                   ufw unattended-upgrades curl

echo "== 3/6 Automatic security updates, reboot at 4 AM if needed"
cat > /etc/apt/apt.conf.d/52mom-auto <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";
EOF

echo "== 4/6 Print server (CUPS): share printers, admin page reachable (firewall limits who)"
systemctl enable --now cups avahi-daemon
cupsctl --share-printers --remote-admin --remote-any
usermod -aG lpadmin "$ADMIN"
# Any driverless printer already plugged in or on her network gets added automatically.
# (Most printers from the last ~10 years. If none is found, add it later on the CUPS page; see README.)
if command -v driverless >/dev/null; then
  n=0
  for uri in $(driverless 2>/dev/null || true); do
    n=$((n+1)); name="Mom-Printer-$n"
    lpadmin -p "$name" -E -v "$uri" -m everywhere -o printer-is-shared=true && echo "added $name ($uri)"
  done
  [ "$n" -gt 0 ] && lpadmin -d Mom-Printer-1 || echo "no printer found yet (fine: plug it in at Mom's)"
fi

echo "== 5/6 Tailscale"
if ! command -v tailscale >/dev/null; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
if ! tailscale status >/dev/null 2>&1; then
  read -rsp "Paste the Tailscale auth key (input hidden): " TSKEY; echo
  tailscale up --auth-key="$TSKEY" --hostname="$HOST"
  unset TSKEY
fi
tailscale ip -4 | head -1 | sed 's/^/Tailscale IP: /'

echo "== 6/6 Firewall + key-only SSH"
ufw --force reset >/dev/null
ufw default deny incoming
ufw default allow outgoing
ufw allow in on tailscale0                       # Jason: SSH + CUPS admin, from anywhere, over Tailscale only
for net in 192.168.1.0/16 10.0.0.0/8 172.16.0.0/12; do
  ufw allow from "$net" to any port 631 proto tcp  # printing from devices on Mom's home network
  ufw allow from "$net" to any port 22 proto tcp   # SSH on the home network (key only) for setup/rescue
done
ufw allow 5353/udp                               # AirPrint/Bonjour discovery (local network only by nature)
ufw --force enable
cat > /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
systemctl reload ssh || systemctl reload sshd

echo
echo "DONE. Next (on the PC): Tailscale admin -> Machines -> $HOST -> ... -> Disable key expiry."
echo "Printer page over Tailscale: https://$HOST:631  (login: $ADMIN + your Pi password)"
