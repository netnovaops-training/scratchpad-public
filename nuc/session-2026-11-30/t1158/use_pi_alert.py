#!/usr/bin/env python3
"""use_pi_alert.py - T1158: switch the Pi's apt-auto.sh and swap-care.sh from anonymous curl (403, alerts lost) to
/usr/local/sbin/pi-alert (token from Pass). Exact-line replacements; refuses if any expected line is missing.
Run on the Pi with sudo (files are root-owned); the caller backed both up to ~/archive/2026-12-01/.
OUTCOME: see T1158 Review in TODO-ALL.md.
"""
import sys

EDITS = {
    "/usr/local/sbin/apt-auto.sh": [(
        '    curl -s --max-time 10 -H "Title: Pi apt $MODE failed" -d "$1 (see $LOG on the Pi)" "$NTFY" > /dev/null\n',
        '    /usr/local/sbin/pi-alert "Pi apt $MODE failed" "$1 (see $LOG on the Pi)"   # T1158: token, not anonymous\n')],
    "/usr/local/sbin/swap-care.sh": [(
        '    curl -s --max-time 10 -H "Title: Pi memory tight" \\n'
        '        -d "swap ${USED_KB} kB used, only ${AVAIL_KB} kB RAM free; swap not refreshed" "$NTFY" > /dev/null\n',
        '    /usr/local/sbin/pi-alert "Pi memory tight" \\n'
        '        "swap ${USED_KB} kB used, only ${AVAIL_KB} kB RAM free; swap not refreshed"   # T1158\n'), (
        '        curl -s --max-time 10 -H "Title: Pi swap refresh failed" -d "$dev" "$NTFY" > /dev/null\n',
        '        /usr/local/sbin/pi-alert "Pi swap refresh failed" "$dev"   # T1158\n')],
}
for path, edits in EDITS.items():
    t = open(path, encoding="utf-8").read()
    for old, new in edits:
        if t.count(old) != 1:
            sys.exit(f"{path}: expected line not found once; nothing written for this file")
        t = t.replace(old, new)
    open(path, "w", encoding="utf-8").write(t)
    print(path, "ok")
