#!/bin/bash
# crowdsec_home_wan.sh (2026-12-08, P1-SEC-crowdsec-revive-bouncer-read-real-visitor). Cron every 10 min on the NUC.
# Why: since the Caddy log carries the real visitor IP (Cf-Connecting-IP, T1082), CrowdSec banned the HOUSE's own
# public IP 7 times in 3 days (12-07/12-08: http-probing, 401/403 brute-force from normal family use). Nothing
# enforced those bans yet; once bans go to Cloudflare that would lock the whole house out of every site.
# The home IP is dynamic (Spectrum), so a static whitelist goes stale: this keeps
# /etc/crowdsec/parsers/s02-enrich/home-wan-whitelist.yaml (in the crowdsec_config volume) on the current
# IPv4 (and IPv6 /64 if the house has one), reloads CrowdSec (SIGHUP) only when it changes, and deletes any
# decision already made against it. The IP is never logged in full.
set -u
C=nuc-homelab-crowdsec-1
F=/etc/crowdsec/parsers/s02-enrich/home-wan-whitelist.yaml
STATE=/home/user/.crowdsec-home-wan
LOG=/home/user/crowdsec-home-wan.log
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

v4=$(curl -4 -s -m 10 https://api.ipify.org || true)
[[ "$v4" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || v4=$(curl -4 -s -m 10 https://ifconfig.me || true)
[[ "$v4" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || { log "no IPv4 answer; kept the old whitelist"; exit 0; }
v6=$(curl -6 -s -m 10 https://api6.ipify.org 2>/dev/null || true)
net6=""
if [[ "$v6" =~ ^[0-9a-fA-F:]+$ ]] && [[ "$v6" == *:* ]]; then
  net6=$(python3 -c 'import ipaddress,sys; print(ipaddress.ip_network(sys.argv[1]+"/64", strict=False))' "$v6" 2>/dev/null || true)
fi
want="$v4 $net6"
have=$(cat "$STATE" 2>/dev/null || true)
if [ "$want" = "$have" ] && docker exec "$C" test -s "$F" 2>/dev/null; then exit 0; fi

{
  echo "# Written by ~/bin/crowdsec_home_wan.sh ($(date '+%F %T')). Do not edit: cron rewrites it every 10 min."
  echo "# The house's own public IP: never ban it (P1-SEC-crowdsec-revive-bouncer-read-real-visitor)."
  echo "name: local/home-wan-whitelist"
  echo "description: \"Never ban the house's own public IP\""
  echo "whitelist:"
  echo "  reason: \"house WAN (dynamic, kept current by cron)\""
  echo "  ip:"
  echo "    - \"$v4\""
  if [ -n "$net6" ]; then echo "  cidr:"; echo "    - \"$net6\""; fi
} | docker exec -i "$C" sh -c "cat > $F" || { log "FAILED to write the whitelist"; exit 1; }

docker kill -s HUP "$C" >/dev/null || { log "FAILED to reload CrowdSec"; exit 1; }
sleep 5
docker exec "$C" cscli decisions delete --ip "$v4" >/dev/null 2>&1 || true
echo "$want" > "$STATE"
log "whitelist set: v4 ${v4%.*}.x${net6:+, v6 /64 set} (was ${have:+set}${have:-empty})"
