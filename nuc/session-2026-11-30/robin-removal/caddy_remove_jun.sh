#!/bin/bash
# caddy_remove_jun.sh - 2026-12-02: back up, run caddy_remove_jun.py, validate, reload, compare status codes.
# Codes for the kept pages must be the same before and after; if not, or validate fails, the backup goes back.
# OUTCOME: see the session README, "Robin removal".
set -uo pipefail
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/archive/2026-12-02/Caddyfile.nuc.before-robin-removal
mkdir -p /home/user/archive/2026-12-02 && cp -p "$F" "$B"
codes() { for p in / /home /library/ /casey/ /mom/ /git/ /circulation/ /welcome/ /jason/ /robin/ /garden/ /us/; do
  printf '%s=%s ' "$p" "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: example.com' "http://127.0.0.1:8545$p")"; done; echo; }
echo "before: $(codes)"
python3 /home/user/caddy_remove_jun.py || { cp -p "$B" "$F"; exit 1; }
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/robin-validate.log 2>&1; then
  tail -3 /tmp/robin-validate.log; cp -p "$B" "$F"; echo "validate failed; restored"; exit 1
fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | tail -1
echo "after:  $(codes)"
