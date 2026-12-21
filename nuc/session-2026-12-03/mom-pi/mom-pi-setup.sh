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
HOST="${HOST:-pat}"   # Jason 12-03: hostname "pat"

echo "== 1/6 Safety check: SSH key present before passwords get turned off"
AK="/home/$ADMIN/.ssh/authorized_keys"
# Jason 12-03: set up from Android (Termius key added with "Export to host"). Also add the PC key (public, safe)
# so Claude on the PC can do the PDF-tools step over Tailscale.
PCKEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICLomWY7BIfTfR+k735/dXFl39JMKr8LnQb5ZHltwxM8 USER@SUPERNOVA -> jason@192.168.1.69"
install -d -m 700 -o "$ADMIN" -g "$ADMIN" "/home/$ADMIN/.ssh"
grep -qF "${PCKEY%% USER*}" "$AK" 2>/dev/null || echo "$PCKEY" >> "$AK"
# Jason's Termius (Android) key, sent 12-03 (public, safe).
TKEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBobaKxCGtWVqLbKJhuDuAD1M77tKrmmonPLzbclgYbf termius-android"
grep -qF "AAAAIBobaKxCGtWVqLbKJhuDuAD1M77tKrmmonPLzbclgYbf" "$AK" 2>/dev/null || echo "$TKEY" >> "$AK"
chown "$ADMIN:$ADMIN" "$AK"; chmod 600 "$AK"
if [ "$(grep -c "^ssh-" "$AK")" -lt 2 ]; then
  echo "Only the PC key is on the Pi. Add the Termius key first (Termius: Keychain -> key -> Export to host), then re-run. Stopping."; exit 1
fi
if [ ! -s "$AK" ]; then
  echo "No SSH key in $AK. Set the public key in Raspberry Pi Imager (or ssh-copy-id) first. Stopping."; exit 1
fi

echo "== 2/6 Name, time zone, updates"
hostnamectl set-hostname "$HOST"
timedatectl set-timezone America/Los_Angeles
export DEBIAN_FRONTEND=noninteractive
# 12-03 fix: this Pi image listed only "noble" + "noble-security" (no noble-updates), so packages clashed
# ("hplip : Depends: libsane1 ... not installable"). Add the normal updates suites. hplip dropped: HP-only,
# her printer is a Brother.
sed -i -E 's/^Suites: noble$/Suites: noble noble-updates noble-backports/' /etc/apt/sources.list.d/ubuntu.sources 2>/dev/null || true
apt-get update
apt-get -y full-upgrade
apt-get -y install cups cups-browsed avahi-daemon ipp-usb printer-driver-gutenprint \
                   ufw unattended-upgrades curl wpasupplicant

echo "== 3/6 Automatic security updates, reboot at 4 AM if needed"
cat > /etc/apt/apt.conf.d/52mom-auto <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";
EOF

echo "== 3b Fewer writes (Jason 12-03: boots from USB, keep busy writes in RAM)"
# Logs live in RAM (max 64 MB, lost on reboot), /tmp in RAM, no access-time writes, compressed RAM swap (zram)
# instead of a swap file. Docker and CUPS data stay on the USB drive.
apt-get -y install zram-tools
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]
Storage=volatile
RuntimeMaxUse=64M
' > /etc/systemd/journald.conf.d/10-ram.conf
systemctl restart systemd-journald
cp -n /usr/share/systemd/tmp.mount /etc/systemd/system/tmp.mount 2>/dev/null || true
systemctl enable tmp.mount 2>/dev/null || true
grep -q 'noatime' /etc/fstab || sed -i -E 's#^(\S+\s+/\s+ext4\s+)(\S+)#\1\2,noatime#' /etc/fstab
printf 'ALGO=zstd
PERCENT=25
' > /etc/default/zramswap; systemctl restart zramswap || true
swapoff /swapfile 2>/dev/null && sed -i '/\/swapfile/d' /etc/fstab && rm -f /swapfile || true

echo "== 3c Docker (for the PDF maker, Gotenberg, added in the next step by Claude)"
# Ubuntu's own packages (docker.io + compose v2). Container logs capped small (fewer USB writes).
# WARNING kept for later: Docker-published ports skip ufw, so every container port must bind to 127.0.0.1.
apt-get -y install docker.io docker-compose-v2
mkdir -p /etc/docker
[ -s /etc/docker/daemon.json ] || printf '{\n  "log-driver": "local",\n  "log-opts": {"max-size": "10m", "max-file": "2"}\n}\n' > /etc/docker/daemon.json
systemctl enable --now docker
systemctl restart docker
usermod -aG docker "$ADMIN"
docker --version

echo "== 4/6 Print server (CUPS): share printers, admin page reachable (firewall limits who)"
systemctl enable --now cups avahi-daemon
cupsctl --share-printers --remote-admin --remote-any
usermod -aG lpadmin "$ADMIN"
# Mom has the same printer as Jason: Brother DCP-L2550DW. Jason 12-03: the Pi is on her Wi-Fi and the printer is
# plugged into the Pi by USB (the Pi bridges USB -> network = the print server). ONLY that printer is added
# (never neighbours' printers), named like Jason's. Order tried:
#   1. driverless over USB (ipp-usb, if the printer offers IPP-over-USB)  2. usb:// with the brlaser driver
#   3. driverless over the network (if it is ever on Wi-Fi itself instead)
PRN="Brother-DCP-L2550DW"
apt-get -y install printer-driver-brlaser
systemctl restart ipp-usb 2>/dev/null || true; sleep 5
uri="$(driverless 2>/dev/null | grep -iE 'DCP-L2550DW|localhost:6000' | head -1 || true)"
model="everywhere"
if [ -z "$uri" ]; then
  uri="$(lpinfo -v 2>/dev/null | awk '/usb:\/\/Brother\/DCP-L2550DW/ {print $2; exit}')"
  model="$(lpinfo -m 2>/dev/null | grep -iE 'brlaser.*DCP-L25[45]0' | head -1 | awk '{print $1}')"
fi
if [ -n "$uri" ] && [ -n "$model" ]; then
  lpadmin -p "$PRN" -E -v "$uri" -m "$model" -o printer-is-shared=true -D "Brother DCP-L2550DW" -L "Mom's house"
  lpadmin -d "$PRN"; echo "added $PRN ($uri, $model)"
else
  echo "Brother not found yet (fine: plug its USB into the Pi, switch it on, run 'sudo bash mom-pi-setup.sh' again)"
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

echo "== 5b Dynamic DNS: msdee.ddns.net follows Mom's home IP (No-IP via ddclient)"
# Jason 12-03: her Spectrum IP changes, so No-IP keeps msdee.ddns.net pointed at it. This ONLY updates the name;
# it opens nothing (no router port forward). Use a No-IP "DDNS Key" (No-IP site -> Dynamic DNS -> DDNS Keys),
# not the account password. Asked here with hidden input, stored root-only (600) in /etc/ddclient.conf.
DDNS_HOST="msdee.ddns.net"
if ! grep -q "$DDNS_HOST" /etc/ddclient.conf 2>/dev/null; then
  apt-get -y install ddclient
  read -rp  "No-IP DDNS Key username (Enter to skip): " NOIP_USER
  if [ -n "$NOIP_USER" ]; then
    read -rsp "No-IP DDNS Key password (hidden): " NOIP_PASS; echo
    umask 077
    cat > /etc/ddclient.conf <<CONF
daemon=300
ssl=yes
use=web, web=https://api.ipify.org/
protocol=dyndns2
server=dynupdate.no-ip.com
login=$NOIP_USER
password='$NOIP_PASS'
$DDNS_HOST
CONF
    unset NOIP_PASS
    chmod 600 /etc/ddclient.conf
    systemctl enable ddclient >/dev/null 2>&1 || true
    systemctl restart ddclient && sleep 5
    ddclient -query 2>/dev/null | tail -2 || true
    echo "$DDNS_HOST now resolves to: $(getent hosts $DDNS_HOST | awk '{print $1}')"
  else
    echo "skipped DDNS (run the script again later to add it)"
  fi
fi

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
echo "Print-from-anywhere address: http://$HOST:631/printers/Brother-DCP-L2550DW"
