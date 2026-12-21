#!/bin/bash
# apt-auto.sh - Pi 5 "alex": apt update check daily, apt upgrade twice a week (2026-11-18).
#
# Jason 11-18: "making sudo apt update install and upgrade check done as cron job".
#   apt-auto.sh check    -> apt-get update, count what could be upgraded (no install)
#   apt-auto.sh upgrade  -> apt-get update + apt-get upgrade (never full-upgrade: no package
#                           removals), then autoclean so old .debs do not sit on the SD card
# Cron: /etc/cron.d/apt-auto (check daily 04:15, upgrade Mon+Thu 04:30).
# Log: /var/log/apt-auto.log (RAM, tmpfs; gone after reboot, by design: SD wear).
# Last result: /home/user/apt-auto.status (one small line per run, survives reboot).
# Failure only: one message to the Pi's ntfy, topic pi-alerts (192.168.1.69:8093).
# Note: an upgrade of docker-ce restarts Docker, so containers restart (restart policies bring them
# back; watchdog.sh re-auths the secrets page).
# OUTCOME: (2026-11-18) first version; see the Review line on the Pi apt item for the first run.
set -u
MODE="${1:-check}"
LOG=/var/log/apt-auto.log
STATUS=/home/user/apt-auto.status
NTFY=http://100.64.0.11:8093/pi-alerts   # T1153 fix 2026-12-01: ntfy is tailnet-only now
export DEBIAN_FRONTEND=noninteractive
APT=(apt-get -q -y -o DPkg::Lock::Timeout=600 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)

fail() {
    echo "$(date '+%F %T') $MODE FAILED: $1" | tee -a "$LOG" > "$STATUS"
    /usr/local/sbin/pi-alert "Pi apt $MODE failed" "$1 (see $LOG on the Pi)"   # T1158: token, not anonymous
    exit 1
}

{ echo "=== $(date '+%F %T') $MODE"; } >> "$LOG"
"${APT[@]}" update >> "$LOG" 2>&1 || fail "apt-get update"
COUNT=$(apt list --upgradable 2>/dev/null | grep -c upgradable)

if [ "$MODE" = upgrade ] && [ "$COUNT" -gt 0 ]; then
    "${APT[@]}" upgrade >> "$LOG" 2>&1 || fail "apt-get upgrade"
    "${APT[@]}" autoclean >> "$LOG" 2>&1
fi

LEFT=$(apt list --upgradable 2>/dev/null | grep -c upgradable)
REBOOT=""
[ -f /var/run/reboot-required ] && REBOOT=" reboot-needed"
echo "$(date '+%F %T') $MODE ok: $COUNT upgradable before, $LEFT after$REBOOT" | tee -a "$LOG" > "$STATUS"
