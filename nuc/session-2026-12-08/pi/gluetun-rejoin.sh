#!/usr/bin/env bash
# gluetun-rejoin - restart the containers that live in gluetun's network when gluetun is newer than they are.
# Installed on the Pi as ~/bin/gluetun-rejoin, cron */2. Written 2026-12-08.
#
# WHY: ctrld, metube, qbittorrent and firefox use network_mode "service:gluetun". When gluetun restarts on its own
# (18:06 UTC 12-08) it gets a fresh network namespace and they stay in the old one: gluetun loses its DNS
# (ctrld on 127.0.0.1:5354), its VPN health check fails in a loop, and grab.example.com gives Cloudflare 502.
# A plain `docker restart` of the four puts them back (done by hand 12-08: metube 200, gluetun healthy).
#
# SAFE: only the four names below, only when gluetun is running and started after them; nothing else is touched.
set -u
SHARED="ctrld metube qbittorrent firefox"     # ctrld first: gluetun needs its DNS
[ "$(docker inspect -f '{{.State.Running}}' gluetun 2>/dev/null)" = "true" ] || exit 0
g=$(date -d "$(docker inspect -f '{{.State.StartedAt}}' gluetun)" +%s)
stale=()
for c in $SHARED; do
  s=$(docker inspect -f '{{.State.StartedAt}}' "$c" 2>/dev/null) || continue
  [ "$(date -d "$s" +%s)" -lt "$g" ] && stale+=("$c")
done
[ ${#stale[@]} -eq 0 ] && exit 0
echo "$(date -Is) gluetun newer than: ${stale[*]} -> restarting"
docker restart "${stale[@]}"
