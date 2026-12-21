#!/usr/bin/env python3
"""tour_caddy_patch.py - 2026-11-28 (T1092 step B): add the tour.example.com site block (backup made by caller).

Jason chose tour.example.com/vegas over vegas.example.com. The *.example.com wildcard already reaches
Caddy through the tunnel (T1082 catch-all), so no DNS or port change: one site block before the help block.
"""
from pathlib import Path

p = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = p.read_text()
anchor = "# help.example.com (2026-11-28)"
assert s.count(anchor) == 1 and "tour.example.com:8545" not in s
block = """# tour.example.com (2026-11-28, T1092 step B): this week's things to do in Las Vegas for Mom, map + list.
# NO sign-in (Mom never set one up). Static; events.json is rewritten Wednesdays by ~/learning-src/vegas_events.py.
http://tour.example.com:8545 {
	bind 127.0.0.1
	import common
	header X-Robots-Tag "noindex, nofollow"
	header Cache-Control "no-cache"
	redir / /vegas/ 302
	redir /vegas /vegas/ 308
	root * /srv/public/tour
	file_server
}

"""
p.write_text(s.replace(anchor, block + anchor))
print("patched")
