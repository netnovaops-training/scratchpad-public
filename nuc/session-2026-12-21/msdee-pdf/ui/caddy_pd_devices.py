"""12-21 AFK: Print Dammit front door = device links (msdee app /api/device/verify), household SSO removed.
In-place edit of ~/nuc-homelab/web/Caddyfile.nuc (bind-mounted single file: r+ / truncate, never a new file)."""
from pathlib import Path
p = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = p.read_text()
i = s.index("(site_printdammit) {"); j = s.index("\n}\n", i) + 3
NEW = '''(site_printdammit) {
	# 2026-12-21 (Jason: "no sign-on at all ... a one-time link that logs our devices in forever"): the household
	# SSO is gone from Print Dammit. Each phone/PC has its own private link /d/<token>; the app on pat sets a cookie
	# and answers /api/device/verify. forward_auth copy_headers deletes any X-Auth-Email a visitor sends when the
	# verify reply lacks it (Caddy anti-spoofing), and /d/* strips it outright. Backup:
	# ~/archive/2026-12-21/Caddyfile.nuc.before-pd-devices. pat's app still accepts only this NUC's address.
	import common

	# /paperless: Mom's own Paperless on pat (ufw: tailscale0 only). Device link first, Paperless login on top.
	handle /paperless* {
		forward_auth http://100.64.0.16:8790 {
			uri /api/device/verify
			copy_headers X-Auth-Email
		}
		@pl_not_mom_or_jason {
			not header_regexp X-Auth-Email ^(user@pm\\.me|user20@example.com\\.com|user21@example.com\\.com)$
		}
		respond @pl_not_mom_or_jason "Only for Mom and Jason." 403
		header X-Robots-Tag "noindex, nofollow"
		request_body {
			max_size 101MB
		}
		reverse_proxy http://100.64.0.16:8000 {
			transport http {
				dial_timeout 5s
				response_header_timeout 120s
			}
		}
	}

	# the device link itself: no gate (the link IS the key); the app checks it and sets the cookie
	handle /d/* {
		request_header -X-Auth-Email
		header X-Robots-Tag "noindex, nofollow"
		header Referrer-Policy no-referrer
		reverse_proxy http://100.64.0.16:8790 {
			transport http {
				dial_timeout 5s
			}
		}
	}

	handle {
		request_body {
			max_size 41MB
		}
		forward_auth http://100.64.0.16:8790 {
			uri /api/device/verify
			copy_headers X-Auth-Email
		}
		@not_mom_or_jason {
			not header_regexp X-Auth-Email ^(user@pm\\.me|user20@example.com\\.com|user21@example.com\\.com)$
		}
		respond @not_mom_or_jason "Print Dammit is only for Mom and Jason." 403
		header X-Robots-Tag "noindex, nofollow"
		reverse_proxy http://100.64.0.16:8790 {
			transport http {
				dial_timeout 5s
				response_header_timeout 90s
			}
		}
	}
}
'''
s = s[:i] + NEW + s[j:]
with open(p, "r+") as f:
    f.seek(0); f.write(s); f.truncate()
print("written")
