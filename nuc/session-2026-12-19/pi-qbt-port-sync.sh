#!/bin/sh
# qbt-port-sync.sh (2026-12-19): gluetun VPN_PORT_FORWARDING_UP_COMMAND runs this with the Proton forwarded port.
# Signs in to qBittorrent (same network namespace, 127.0.0.1:8080) with QBT_USER/QBT_PASS from Proton Pass
# (Local accounts/Pi qBittorrent WebUI ...) and sets the listen port. Never prints the password or cookie.
# Tested 2026-12-19: login 204 + cookie QBT_SID_8080; busybox wget has no cookie jar, so the header is parsed.
PORT="${1%%,*}"
[ -n "$PORT" ] || { echo "qbt-port-sync: no port"; exit 1; }
i=0
while [ $i -lt 30 ]; do
  SID=$(wget -S -q -T 5 -O /dev/null --post-data "username=$QBT_USER&password=$QBT_PASS" \
        http://127.0.0.1:8080/api/v2/auth/login 2>&1 | sed -n "s/.*[Ss]et-[Cc]ookie: *\(QBT_SID_8080=[^;]*\).*/\1/p")
  [ -n "$SID" ] && break
  i=$((i+1)); sleep 10
done
[ -n "$SID" ] || { echo "qbt-port-sync: login failed"; exit 1; }
wget -q -T 5 -O /dev/null --header "Cookie: $SID" \
  --post-data "json={\"listen_port\":$PORT,\"random_port\":false,\"upnp\":false}" \
  http://127.0.0.1:8080/api/v2/app/setPreferences && echo "qbt-port-sync: listen port set to $PORT"
