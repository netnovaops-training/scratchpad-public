#!/bin/bash
# swap-care.sh - NUC: weekly safe swap refresh; never reboots (2026-11-18).
#
# Jason 11-18: "a script to clear the swap periodically or a simple reboot once a week if there are no
# rebootable updates, so that this swap can rebuild itself and repair rather than build up and crash".
# Check that day: swap 4.3 of 8 GB (/swap.img, mostly Paperless's idle granian pages), 11.4 GB RAM
# available, memory pressure (PSI) 0.00, nothing swapping in or out, no OOM kills. Housekeeping, not a fix.
#
# The NUC does NOT reboot itself: it is the public edge (every site down ~5 min) and reboots go through the
# planned maint_notice / pc_maint flow (memory: NUC reboot checklist). When an update asks for a reboot,
# this only leaves a note; nuc_alert_mail.py (server's cron, 05:20) emails Jason and removes the note.
# Swap refresh only when safe: used > 256 MB AND MemAvailable > 1.5x used + 512 MB. Each device is turned
# off and on again by name (priority kept when it is >= 0; /swap.img uses the default -1).
# Cron: /etc/cron.d/swap-care (Sun 05:00, root). Log: /var/log/swap-care.log.
# Copy of the Pi version (D:\scratchpad\pi\swap-care.sh, tested there 11-18).
# OUTCOME: (2026-11-18) first version; see the Review line on the swap item for the first run.
set -u
LOG=/var/log/swap-care.log
ALERT=/home/user/swap-care.alert
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
alert() { say "ALERT: $*"; echo "$(date '+%F %T') $*" >> "$ALERT"; chown server:server "$ALERT"; }

if [ -f /var/run/reboot-required ]; then
    alert "an update needs a NUC reboot ($(tr '\n' ' ' < /var/run/reboot-required.pkgs 2>/dev/null)); plan it with the reboot checklist"
fi

USED_KB=$(awk 'NR>1 {s+=$4} END {print s+0}' /proc/swaps)
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$USED_KB" -le 262144 ]; then
    say "swap ${USED_KB} kB used: nothing to do"
    exit 0
fi
NEED_KB=$(( USED_KB * 3 / 2 + 524288 ))
if [ "$AVAIL_KB" -lt "$NEED_KB" ]; then
    alert "memory tight: swap ${USED_KB} kB used, only ${AVAIL_KB} kB RAM available; swap not refreshed"
    exit 1
fi
mapfile -t DEVS < <(awk 'NR>1 {print $1" "$5}' /proc/swaps)
for d in "${DEVS[@]}"; do
    dev=${d% *}; prio=${d#* }
    if [ "$prio" -ge 0 ]; then on=(swapon -p "$prio" "$dev"); else on=(swapon "$dev"); fi
    if swapoff "$dev" && "${on[@]}"; then
        say "refreshed $dev (prio $prio)"
    else
        "${on[@]}" 2>/dev/null
        alert "swap refresh failed on $dev"
    fi
done
say "after: $(awk 'NR>1 {print $1" used "$4" kB"}' /proc/swaps | tr '\n' ' ')"
