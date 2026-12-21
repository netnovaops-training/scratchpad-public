#!/usr/bin/env bash
# sudo-hwmon-auditfix-2026-11-24.sh - NUC drive SMART job: audit 2026-11-24 fixes #4 and #20 (approved by Jason 11-24).
#
#   sudo bash ~/nuc-homelab/sudo/sudo-hwmon-auditfix-2026-11-24.sh
#
# What it does (each step prints one line; re-running is safe):
#   0  backup: /usr/local/sbin/nuc_smart_prom.py and /etc/cron.d/hwmon-smart -> /root/hwmon-backup-<ts>/
#   1  installs the fixed ~/hwmon/nuc_smart_prom.py root-owned 0755 to /usr/local/sbin (the cron job runs that copy):
#      #4  writes the .prom with no symlink following (folders opened O_NOFOLLOW, temp O_CREAT|O_EXCL|O_NOFOLLOW),
#          so "server", who owns ~/hwmon/textfile, can no longer point root's write at another file.
#      #20 calls /usr/sbin/smartctl by full path.
#   2  rewrites /etc/cron.d/hwmon-smart with PATH=/usr/sbin:/usr/bin:/sbin:/bin, so smartctl is found either way.
#   3  runs the job once and prints read_ok per drive (1 = SMART read).
# Checked 11-24 before writing: the fixed script passed a symlinked-temp test, a symlinked-folder test and a
# fixture run on the NUC as "server" (~/auditfix-test/t_hwmon.py).
# UNDO: cp -p /root/hwmon-backup-<ts>/nuc_smart_prom.py /usr/local/sbin/ ; cp -p /root/hwmon-backup-<ts>/hwmon-smart /etc/cron.d/
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
ts=$(date +%Y%m%d-%H%M%S)
bk=/root/hwmon-backup-$ts
mkdir -p "$bk"
cp -p /usr/local/sbin/nuc_smart_prom.py "$bk/" 2>/dev/null || true
cp -p /etc/cron.d/hwmon-smart "$bk/" 2>/dev/null || true
echo "0. backup in $bk"
grep -q 'write_safely' /home/user/hwmon/nuc_smart_prom.py || { echo "~/hwmon/nuc_smart_prom.py is not the fixed version; stopping"; exit 1; }
install -o root -g root -m 0755 /home/user/hwmon/nuc_smart_prom.py /usr/local/sbin/nuc_smart_prom.py
echo "1. installed fixed /usr/local/sbin/nuc_smart_prom.py"
cat > /etc/cron.d/hwmon-smart <<'EOF'
# hardware health (2026-11-24): NUC drive SMART -> /home/user/hwmon/textfile/nuc_smart.prom (node-exporter)
# PATH: smartctl lives in /usr/sbin (audit 2026-11-24 #20); the script also calls it by full path.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
*/5 * * * * root /usr/bin/python3 /usr/local/sbin/nuc_smart_prom.py >> /var/log/hwmon-smart.log 2>&1
EOF
chmod 0644 /etc/cron.d/hwmon-smart
echo "2. /etc/cron.d/hwmon-smart has PATH=/usr/sbin:/usr/bin:/sbin:/bin"
/usr/bin/python3 /usr/local/sbin/nuc_smart_prom.py --print | grep 'read_ok{' | sed 's/^/3. /'
ls -l /home/user/hwmon/textfile/nuc_smart.prom
echo "UNDO: cp -p $bk/nuc_smart_prom.py /usr/local/sbin/ ; cp -p $bk/hwmon-smart /etc/cron.d/"
