#!/bin/bash
# pass_cli_nightly.sh (NUC cron 05:15, after the 04:30/04:45 container auto-updates). Runs pass_cli_update.sh here,
# then copies the pin to the Pi and runs it there. Mails (via ~/*.alert) ONLY when something changed or failed.
set -u
PIN=/home/user/nuc-homelab/pass-cli.pin
U=/home/user/bin/pass_cli_update.sh
PI="ssh -o BatchMode=yes -o ConnectTimeout=15 -p 1143 jason@100.64.0.11"
N=$("$U" "$PIN" 2>&1 | tail -1)
if scp -q -o BatchMode=yes -o ConnectTimeout=15 -P 1143 "$PIN" jason@100.64.0.11:pass-cli.pin 2>/dev/null; then
  P=$($PI '/home/user/bin/pass_cli_update.sh /home/user/pass-cli.pin' 2>&1 | tail -1)
else P="FAILED pi: not reached"; fi
echo "$(date '+%F %T') nuc: $N | pi: $P" >> /home/user/pass-cli-nightly.log
case "$N$P" in *OK*|*FAILED*) printf 'pass-cli nightly update\n\nNUC: %s\nPi:  %s\n\nPin: ~/nuc-homelab/pass-cli.pin. Log: ~/pass-cli-nightly.log\n' "$N" "$P" > /home/user/pass-cli-update.alert ;; esac
# 2026-12-08: also print the result line. The PC's pass_cli_update.ps1 now calls this script after its own step
# (one command updates PC + NUC + Pi) and shows this line.
echo "nuc: $N | pi: $P"
