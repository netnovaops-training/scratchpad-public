#!/usr/bin/env python3
"""tour_caddy_patch2.py - 2026-11-28: Vegas gets its own resources + calendar feeds (backup made by caller).

Jason: "Vegas need it's own resources". tour.example.com/vegas/help/ serves the SAME files as
help.example.com/las-vegas/ (one copy on disk, so the two never drift). .ics feeds get text/calendar and a
12-hour cache hint for Apple/Google/Proton subscriptions.
"""
from pathlib import Path

p = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = p.read_text()
old = """	redir / /vegas/ 302
	redir /vegas /vegas/ 308
	root * /srv/public/tour
	file_server
}
"""
new = """	redir / /vegas/ 302
	redir /vegas /vegas/ 308
	redir /vegas/help /vegas/help/ 308
	@ics path *.ics
	header @ics Content-Type "text/calendar; charset=utf-8"
	header @ics Cache-Control "public, max-age=3600"
	# Vegas's own resources page = the Las Vegas help list, same files (2026-11-28).
	handle_path /vegas/help/* {
		root * /srv/public/help/las-vegas
		file_server
	}
	handle {
		root * /srv/public/tour
		file_server
	}
}
"""
i = s.index("http://tour.example.com:8545 {")
assert s.count(old, i, i + 800) == 1
s = s[:i] + s[i:].replace(old, new, 1)
p.write_text(s)
print("patched")
