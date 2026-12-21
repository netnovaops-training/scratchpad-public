#!/bin/bash
# add_tv_site.sh - publish the ErsatzTV admin UI as https://tv.example.com through the NUC Caddy (2026-12-01).
# Sign-in (forward_auth 8113) + admin_only (Jason's two addresses), same shape as site_sandbox. No new port:
# the tunnel's wildcard already lands *.example.com on Caddy 127.0.0.1:8545 (tv. answered Caddy 404 before).
# Gate check after reload (memory forward-auth-catchall-host): signed-out tv. must NOT be 200; otherwise roll back.
# OUTCOME: see the session README, "ErsatzTV".
set -euo pipefail
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=$F.bak-before-tv-20261201
grep -q "tv.example.com" "$F" && { echo "tv. already in Caddyfile; nothing done"; exit 1; }
cp -p "$F" "$B"
cat >> "$F" <<'EOF'

# ---------------------------------------------------------------------------
#  tv. -- ErsatzTV admin UI (live TV channels for Jellyfin). 2026-12-01, Jason: "Install ErsatzTV to jellyfin".
#  Admin only: sign-in, then admin_only. Jellyfin does NOT come this way; it reads the tuner and guide over
#  the compose network (http://ersatztv:8409), so no IPTV path needs to skip the gate.
# ---------------------------------------------------------------------------
(site_tv) {
	header X-Robots-Tag "noindex, nofollow"
	header -Server

	handle /__sso* {
		reverse_proxy 127.0.0.1:8113 {
			header_up X-Forwarded-Host {host}
		}
	}

	handle {
		forward_auth 127.0.0.1:8113 {
			uri /verify
			copy_headers X-Auth-Email X-Auth-Level
			header_up X-Forwarded-Uri {http.request.orig_uri}
			header_up X-Forwarded-Host {host}
			header_up X-Forwarded-Method {method}
		}
		import admin_only
		reverse_proxy 127.0.0.1:8409 {
			import appproxy
		}
	}
}
http://tv.example.com:8545 {
	bind 127.0.0.1
	import site_tv example.com example.com
}
EOF
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/tv-validate.log 2>&1; then
  tail -3 /tmp/tv-validate.log; cp -p "$B" "$F"; echo "validate failed; restored"; exit 1
fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
sleep 2
code=$(curl -s -o /dev/null -w "%{http_code}" -H "Host: tv.example.com" http://127.0.0.1:8545/)
echo "signed-out tv. -> $code"
if [ "$code" = 200 ]; then
  cp -p "$B" "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
  echo "gate OPEN (200); rolled back"; exit 1
fi
echo "ok"
