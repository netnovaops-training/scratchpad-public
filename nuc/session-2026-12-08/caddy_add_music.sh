#!/bin/bash
# Add music.example.com -> Navidrome on the Pi (2026-12-08, ticket P2-NET-music-example-com-navidrome-phone-off).
# Web UI behind the house sign-in; /rest/* (Subsonic API for phone apps) left to Navidrome's own token auth, as the
# existing music comment block in Caddyfile.nuc describes. In-place edit, validate, reload, status diff, rollback.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-music-20261208
HOSTS="music drop abyss grab www todo status"
st() { for h in $HOSTS; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       printf "music-rest %s\n" "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: music.example.com' http://127.0.0.1:8545/rest/ping.view)"; }
cp -p "$F" "$B"; st > /tmp/mu_before.txt
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; L = open(p).read().split("\n")
i = next(n for n, l in enumerate(L) if l.startswith("#  Streaming needs: long timeouts"))
j = next(n for n in range(i, len(L)) if L[n].startswith("# ====="))
block = r'''(site_music) {
	header X-Robots-Tag "noindex, nofollow"
	header -Server
	request_header -X-Auth-Email
	request_header -X-Auth-Level

	handle /__sso* {
		reverse_proxy 127.0.0.1:8113 {
			header_up X-Forwarded-Host {host}
		}
	}

	# Subsonic API: phone apps (Symfonium, Tempo, DSub). Navidrome checks user + salted token on every request.
	handle /rest/* {
		reverse_proxy 100.64.0.11:4533 {
			import appproxy
			flush_interval -1
			transport http {
				read_timeout 12h
			}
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
		reverse_proxy 100.64.0.11:4533 {
			import appproxy
			flush_interval -1
			transport http {
				read_timeout 12h
			}
		}
	}
}
# 2026-12-08: route restored. The NUC reaches the Pi over Tailscale (100.64.0.10), outside Navidrome's
# ND_EXTAUTH_TRUSTEDSOURCES (192.168.1.0/24), so Navidrome still asks for its own login after the house sign-in.
http://music.example.com:8545 {
	bind 127.0.0.1
	import site_music example.com example.com
}'''.split("\n")
L[j + 1:j + 1] = block
with open(p, "r+") as f:
    f.seek(0); f.write("\n".join(L)); f.truncate()
print("inserted after line", j + 1)
PY
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/mu_val.txt 2>&1; then
  grep -i error /tmp/mu_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/mu_after.txt; paste /tmp/mu_before.txt /tmp/mu_after.txt
if ! diff <(grep -v "^music" /tmp/mu_before.txt) <(grep -v "^music" /tmp/mu_after.txt) >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "OTHER HOSTS CHANGED - rolled back"; exit 1; fi
echo OK
