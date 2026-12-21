#!/bin/bash
# swap-care.sh - Pi 5 "alex": reboot when an update asks for it, else refresh swap safely (2026-11-18).
#
# Jason 11-18: "a script to clear the swap periodically or a simple reboot once a week if there are no
# rebootable updates, so that this swap can rebuild itself and repair rather than build up and crash".
# Check that day: swap held ~1 GB of idle pages (firefox, liquidsoap) in zram (compressed RAM, no SD
# writes), 2.2 GB RAM still available, no OOM kills in 21 days uptime, nothing swapping in or out.
# So swap is not leaking; this job is housekeeping, not a fix.
#
# 1) /var/run/reboot-required exists (apt upgrade, Mon+Thu 04:30) -> reboot now (05:00 slot).
# 2) Otherwise refresh swap only when it is safe: used swap > 256 MB AND MemAvailable > 1.5x used
#    + 512 MB. swapoff pulls pages back into RAM, then the same device is turned back on with its
#    old priority. zram0 is set up by rpi-swap, not fstab, so "swapon -a" would NOT bring it back:
#    each device is re-enabled by name.
# 3) Not safe -> no change, one ntfy message (pi-alerts) because memory is genuinely tight.
# Cron: /etc/cron.d/swap-care (Thu + Sun 05:00). Log: /var/log/swap-care.log (RAM).
# OUTCOME: (2026-11-18) first version; see the Review line on the swap item for the first run.
set -u
LOG=/var/log/swap-care.log
NTFY=http://100.64.0.11:8093/pi-alerts   # T1153 fix 2026-12-01: ntfy is tailnet-only now
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }

if [ -f /var/run/reboot-required ]; then
    say "reboot-required ($(tr '\n' ' ' < /var/run/reboot-required.pkgs 2>/dev/null)) -> rebooting"
    sync
    systemctl reboot
    exit 0
fi

USED_KB=$(awk 'NR>1 {s+=$4} END {print s+0}' /proc/swaps)
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$USED_KB" -le 262144 ]; then
    say "swap ${USED_KB} kB used: nothing to do"
    exit 0
fi
NEED_KB=$(( USED_KB * 3 / 2 + 524288 ))
if [ "$AVAIL_KB" -lt "$NEED_KB" ]; then
    say "swap ${USED_KB} kB, RAM available ${AVAIL_KB} kB < ${NEED_KB}: NOT refreshing"
    /usr/local/sbin/pi-alert "Pi memory tight" \
        "swap ${USED_KB} kB used, only ${AVAIL_KB} kB RAM free; swap not refreshed"   # T1158: token, not anonymous
    exit 1
fi
# device + priority, read before turning anything off
mapfile -t DEVS < <(awk 'NR>1 {print $1" "$5}' /proc/swaps)
for d in "${DEVS[@]}"; do
    dev=${d% *}; prio=${d#* }
    if swapoff "$dev" && swapon -p "$prio" "$dev"; then
        say "refreshed $dev (prio $prio)"
    else
        say "FAILED to refresh $dev"
        /usr/local/sbin/pi-alert "Pi swap refresh failed" "$dev"   # T1158
        swapon -p "$prio" "$dev" 2>/dev/null
    fi
done
say "after: $(awk 'NR>1 {print $1" used "$4" kB"}' /proc/swaps | tr '\n' ' ')"
