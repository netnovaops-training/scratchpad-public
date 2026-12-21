"""12-18 Jason: "make the screensaver a non SSO version with relax subname ... on the /home it becomes a shortcut".
Adds the public relax.example.com block (static only) and sends gallery /screen/ there. Writes Caddyfile.nuc
IN PLACE (same inode: caddy-nuc bind-mounts the file). Run on the NUC; idempotent."""
import pathlib
P = pathlib.Path("/home/user/nuc-homelab/web/Caddyfile.nuc"); t = P.read_text()
BLOCK = r'''# 2026-12-18 Jason: "make the screensaver a non SSO version with relax subname moving the caddy; on the /home it
# becomes a shortcut to the non SSO subdomain". PUBLIC, NO forward_auth, BY JASON'S WORD. Static files only, no
# service behind it: the /screen app files (same folder as gallery /screen, one copy), the scene sounds and a public
# index (relax/index.json from build_screen_index.py: no video clips, no AI art - Jason picked the living scenes,
# radio and sounds). Backup files, the preview folder and every other media folder answer 404. Weather only from the
# visitor's own device (asks first); radio streams play from the stations' own servers.
http://relax.example.com:8545 {
	bind 127.0.0.1
	header X-Robots-Tag "noindex, nofollow"
	header -Server
	header Content-Security-Policy "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' https: blob:; connect-src 'self' https://api.open-meteo.com; frame-src 'self'; frame-ancestors 'self'; worker-src 'self' blob:; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'"
	header X-Content-Type-Options "nosniff"
	header Referrer-Policy "no-referrer"
	header Strict-Transport-Security "max-age=31536000; includeSubDomains"
	header Permissions-Policy "geolocation=(self), display-capture=(self), microphone=(), camera=(), payment=(), usb=()"
	@page path / /index.html /living.html
	header @page Cache-Control "no-cache"
	@blocked path_regexp (\.before-|\.bak|\.orig|/preview/|\.py$|\.sh$)
	handle @blocked {
		respond "Not found." 404
	}
	handle /media/index.json {
		root * /srv/screensaver/relax
		rewrite * /index.json
		file_server
	}
	handle_path /media/sounds/* {
		root * /srv/screensaver/sounds
		file_server
	}
	handle /media/* {
		respond "Not found." 404
	}
	handle {
		root * /srv/screensaver/app
		file_server
	}
}

'''
ANCHOR = "# T1082 (2026-11-28): any other *.example.com name"
if "http://relax.example.com:8545" not in t:
    assert t.count(ANCHOR) == 1; t = t.replace(ANCHOR, BLOCK + ANCHOR)
G = "http://gallery.example.com:8545 {\n\tbind 127.0.0.1\n\theader X-Robots-Tag \"noindex, nofollow\"\n\theader -Server\n"
R = ("\t# 12-18 Jason: the screensaver moved to the public relax.example.com (no sign-in); the page itself goes\n"
     "\t# there. /screen/media/* (video clips, AI art) stays here, signed-in only.\n"
     "\t@relax path /screen /screen/ /screen/index.html\n\tredir @relax https://relax.example.com/ 302\n")
if "@relax path /screen" not in t:
    assert t.count(G) == 1; t = t.replace(G, G + R)
with open(P, "r+") as f: f.seek(0); f.write(t); f.truncate()   # in place: keeps the inode
print("ok")
