#!/usr/bin/env bash
# pat-extras-setup.sh (2026-12-13, ticket P1-OPS-ms-pat-pi-ssh-850-tailscale). Run on Ms Pat's Pi after
# mom-pi-setup.sh:   sudo bash pat-extras-setup.sh        Safe to re-run (every step checks first).
#
# Jason 12-13 (testing 12-14): SSH only on 850 over Tailscale; msdee.ddns.net kept alive pointing at her
# Tailscale IP (No-IP DDNS key, never the account password); a USB stick for files that the Pi must NOT need
# to boot; logs in RAM, sent to the NUC, written to disk once a week; every PDF kept on the USB and sent on to
# Hermes; a weekly job that updates and finishes the install.
#
# What it sets up (all of it keeps working with NO USB plugged in):
#   1 SSH on 850 only (ufw already lets in only tailscale0 + printing from her home network)
#   2 USB: any ext4 stick labelled PAT-USB mounts at /mnt/pat-usb (nofail + 10 s timeout: boot never waits)
#   3 fewer SD writes: rsyslog off (journald already keeps logs in RAM, 64 MB), weekly journal export
#   4 pat-logship: journal -> NUC Loki (100.64.0.10:3100) over Tailscale, nothing written locally
#   5 pat-pdfs (hourly): new PDFs from print-dammit copied to /mnt/pat-usb/pdfs/<year-month>/ (never deletes)
#   6 pat-ddns (every 30 min): msdee.ddns.net -> her Tailscale IPv4, only if /etc/pat/noip.env exists
#   7 pat-weekly (Sun 03:30): updates, rebuild print-dammit when the NUC pushed new code, journal export,
#     clean old images, re-check this setup
# The NUC does the rest: pulls PDFs for Hermes, pushes code updates (ssh -p 850 from 100.64.0.10 only).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }
ADMIN="${SUDO_USER:-jason}"
HOMED="/home/$ADMIN"
NUC_TS=100.64.0.10
say() { echo "== $*"; }

say "1/7 SSH on 850 only"
printf '# 2026-12-13 (Jason): SSH only on 850. Reachable only over Tailscale: ufw allows tailscale0, no LAN ssh rule.\nPort 850\n' \
  > /etc/ssh/sshd_config.d/05-port.conf
sshd -t
systemctl daemon-reload
systemctl restart ssh.socket 2>/dev/null || systemctl restart ssh
for n in 10.0.0.0/8 172.16.0.0/12 192.168.1.0/16; do ufw delete allow from "$n" to any port 22 proto tcp >/dev/null 2>&1 || true; done
# NUC key: lets the NUC pull PDFs and push code. Only from the NUC's Tailscale address, no forwarding/pty.
NUCKEY_FILE="$HOMED/.ssh/nuc.pub"
if [ -s "$NUCKEY_FILE" ]; then
  K=$(cut -d' ' -f1,2 "$NUCKEY_FILE")
  grep -qF "$K" "$HOMED/.ssh/authorized_keys" || \
    echo "from=\"$NUC_TS\",no-port-forwarding,no-agent-forwarding,no-X11-forwarding $K server@nuc" >> "$HOMED/.ssh/authorized_keys"
fi

say "2/7 USB stick (label PAT-USB, optional)"
mkdir -p /mnt/pat-usb
if ! grep -q 'LABEL=PAT-USB' /etc/fstab; then
  echo 'LABEL=PAT-USB /mnt/pat-usb ext4 nofail,noatime,commit=600,x-systemd.device-timeout=10s 0 2' >> /etc/fstab
fi
systemctl daemon-reload
mount /mnt/pat-usb 2>/dev/null || echo "   no PAT-USB stick plugged in: fine, everything still works; PDFs wait on the SD card"
cat > /usr/local/sbin/pat-usb-prepare <<'EOF'
#!/bin/bash
# pat-usb-prepare /dev/sdX  -- ERASES the stick and makes it the PAT-USB drive. Asks first.
set -euo pipefail
d="${1:?usage: sudo pat-usb-prepare /dev/sdX (see: lsblk)}"
case "$d" in /dev/mmcblk*) echo "That is the SD card. Stopping."; exit 1;; esac
lsblk -o NAME,SIZE,MODEL,TRAN "$d"
read -r -p "ERASE everything on $d and make it PAT-USB? type YES: " a; [ "$a" = YES ] || exit 1
umount "${d}"?* 2>/dev/null || true
wipefs -a "$d"; echo 'type=83' | sfdisk "$d"; sleep 2
mkfs.ext4 -F -L PAT-USB "${d}1"; mount /mnt/pat-usb && mkdir -p /mnt/pat-usb/{pdfs,logs} && echo "PAT-USB ready"
EOF
chmod 755 /usr/local/sbin/pat-usb-prepare

say "3/7 fewer SD card writes"
systemctl disable --now rsyslog 2>/dev/null || true      # journald (RAM, 64 MB) keeps every log line
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=64M\nForwardToSyslog=no\n' > /etc/systemd/journald.conf.d/10-ram.conf
systemctl restart systemd-journald

say "4/7 logs to the NUC (pat-logship)"
cat > /usr/local/sbin/pat-logship <<'EOF'
#!/usr/bin/env python3
"""pat-logship: follow the journal and push lines to the NUC's Loki over Tailscale. Writes nothing to disk
(cursor in /run). If the NUC is down, lines wait in memory (capped at 5,000) and the oldest are dropped."""
import collections, json, subprocess, time, urllib.request
URL = "http://100.64.0.10:3100/loki/api/v1/push"
buf = collections.deque(maxlen=5000)
cur_file = "/run/pat-logship.cursor"
try:
    cursor = open(cur_file).read().strip()
except OSError:
    cursor = ""
cmd = ["journalctl", "-f", "-o", "json", "--no-tail"] + ([f"--after-cursor={cursor}"] if cursor else ["--since", "-10min"])
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
last = time.time()
def flush():
    global cursor
    if not buf:
        return
    streams = {}
    for ts, unit, prio, msg, c in buf:
        streams.setdefault((unit, prio), []).append([ts, msg])
    body = {"streams": [{"stream": {"host": "pat", "job": "journal", "unit": u, "priority": pr}, "values": v}
                        for (u, pr), v in streams.items()]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
        cursor = buf[-1][4]
        open(cur_file, "w").write(cursor)
        buf.clear()
    except Exception:
        pass   # NUC unreachable: keep the lines, try again next round
for line in p.stdout:
    try:
        e = json.loads(line)
    except ValueError:
        continue
    msg = e.get("MESSAGE")
    if isinstance(msg, list):
        msg = bytes(msg).decode("utf-8", "replace")
    unit = e.get("_SYSTEMD_UNIT") or e.get("SYSLOG_IDENTIFIER") or "kernel"
    buf.append((str(int(e.get("__REALTIME_TIMESTAMP", time.time() * 1e6)) * 1000), unit, e.get("PRIORITY", "6"),
                str(msg)[:4000], e.get("__CURSOR", "")))
    if len(buf) >= 200 or time.time() - last > 15:
        flush(); last = time.time()
EOF
chmod 755 /usr/local/sbin/pat-logship
cat > /etc/systemd/system/pat-logship.service <<'EOF'
[Unit]
Description=Send journal lines to the NUC (Loki over Tailscale); nothing written to disk
After=network-online.target tailscaled.service
Wants=network-online.target
[Service]
ExecStart=/usr/local/sbin/pat-logship
Restart=always
RestartSec=30
MemoryMax=80M
Nice=10
[Install]
WantedBy=multi-user.target
EOF

say "5/7 PDFs to the USB stick (pat-pdfs, hourly)"
cat > /usr/local/sbin/pat-pdfs <<EOF
#!/bin/bash
# Copy new print-dammit PDFs to the USB stick, by month. Never deletes. No stick = nothing to do (PDFs stay on SD).
mountpoint -q /mnt/pat-usb || exit 0
src="$HOMED/print-files/files"; [ -d "\$src" ] || exit 0
find "\$src" -maxdepth 1 -name '*.pdf' -newermt '-40 days' -print0 | while IFS= read -r -d '' f; do
  m=\$(date -r "\$f" +%Y-%m); mkdir -p "/mnt/pat-usb/pdfs/\$m"
  [ -e "/mnt/pat-usb/pdfs/\$m/\${f##*/}" ] || cp -p "\$f" "/mnt/pat-usb/pdfs/\$m/"
done
EOF
chmod 755 /usr/local/sbin/pat-pdfs

say "6/7 msdee.ddns.net -> Tailscale IP (pat-ddns, every 30 min)"
mkdir -p /etc/pat; chmod 700 /etc/pat
cat > /usr/local/sbin/pat-ddns <<'EOF'
#!/bin/bash
# Keep msdee.ddns.net pointing at this Pi's Tailscale IPv4 (only tailnet devices can use it).
# /etc/pat/noip.env (root, 600): NOIP_USER=<DDNS key username>  NOIP_PASS=<DDNS key password>
# Written by the PC (pass-cli -> ssh stdin); never typed, never printed.
# OUTCOME 2026-12-22: this used to exit 0 without a word when the key was missing or refused, so the timer looked
# green while the name still pointed at the home IP. Now: missing key = a journal line, refused update = red unit.
set -u
[ -r /etc/pat/noip.env ] || { echo "ddns NOT running: /etc/pat/noip.env is missing (No-IP DDNS key)"; exit 0; }
. /etc/pat/noip.env
ip=$(tailscale ip -4 2>/dev/null | head -1); [ -n "$ip" ] || { echo "ddns skipped: no Tailscale IP yet"; exit 0; }
last=$(cat /run/pat-ddns.last 2>/dev/null)
[ "$ip" = "$last" ] && [ "$(find /run/pat-ddns.last -mmin -1440 2>/dev/null)" ] && exit 0
r=$(curl -s -m 20 -u "$NOIP_USER:$NOIP_PASS" -A "pat-ddns/1.0" \
     "https://dynupdate.no-ip.com/nic/update?hostname=msdee.ddns.net&myip=$ip")
case "$r" in good*|nochg*) echo "$ip" > /run/pat-ddns.last; echo "ddns ok ${r%% *} $ip";;
  *) echo "ddns refused: ${r:0:40}"; exit 1;; esac
EOF
chmod 755 /usr/local/sbin/pat-ddns

say "7/7 weekly care (pat-weekly, Sunday 03:30)"
cat > /usr/local/sbin/pat-weekly <<EOF
#!/bin/bash
# Weekly: updates, new print-dammit code (pushed by the NUC to ~/print-dammit), weekly log write, cleanup,
# re-run the setup so anything unfinished gets finished. Every step may fail without stopping the rest.
exec > >(systemd-cat -t pat-weekly) 2>&1
export DEBIAN_FRONTEND=noninteractive
apt-get update -q && apt-get -y -q -o Dpkg::Options::=--force-confold full-upgrade && apt-get -y autoremove -q || echo "apt step failed"
pd="$HOMED/print-dammit"
if [ -f "\$pd/compose.yml" ]; then
  h=\$(cd "\$pd" && find . -maxdepth 1 -type f \\( -name '*.py' -o -name Dockerfile -o -name compose.yml \\) -exec sha256sum {} + | sort | sha256sum | cut -c1-16)
  if [ "\$h" != "\$(cat /var/lib/pat-weekly.codehash 2>/dev/null)" ]; then
    (cd "\$pd" && docker compose build -q && docker compose up -d) && echo "\$h" > /var/lib/pat-weekly.codehash || echo "print-dammit rebuild failed (old one keeps running)"
  fi
  (cd "\$pd" && docker compose pull -q gotenberg && docker compose up -d gotenberg) || true
fi
docker image prune -f >/dev/null 2>&1 || true
out=/mnt/pat-usb/logs; mountpoint -q /mnt/pat-usb || out=/var/log/pat-weekly
mkdir -p "\$out"; journalctl --since "-7 days" -o short-iso | gzip -6 > "\$out/journal-\$(date +%F).gz"
find "\$out" -name 'journal-*.gz' -mtime +180 -delete
[ -f "$HOMED/pat-recover/mom-pi/pat-extras-setup.sh" ] && bash "$HOMED/pat-recover/mom-pi/pat-extras-setup.sh" >/dev/null 2>&1 || true
/usr/local/sbin/pat-pdfs
echo "pat-weekly done \$(date -Is)"
EOF
chmod 755 /usr/local/sbin/pat-weekly

unit() {  # name, schedule, description
  printf '[Unit]\nDescription=%s\n[Service]\nType=oneshot\nExecStart=/usr/local/sbin/%s\nNice=10\n' "$3" "$1" > "/etc/systemd/system/$1.service"
  printf '[Unit]\nDescription=%s (timer)\n[Timer]\nOnCalendar=%s\nRandomizedDelaySec=300\nPersistent=true\n[Install]\nWantedBy=timers.target\n' "$3" "$2" > "/etc/systemd/system/$1.timer"
}
unit pat-pdfs hourly "Copy new PDFs to the USB stick"
unit pat-ddns "*:0/30" "Keep msdee.ddns.net on the Tailscale IP"
unit pat-weekly "Sun 03:30" "Weekly updates, code refresh, log write, finish setup"
systemctl daemon-reload
systemctl enable --now pat-logship.service pat-pdfs.timer pat-ddns.timer pat-weekly.timer >/dev/null
say "done. Timers:"; systemctl list-timers 'pat-*' --no-pager | head -6
