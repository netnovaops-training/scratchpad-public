"""caddy_home_beta.py - part 3/7: add the gated /home-beta route to ~/nuc-homelab/web/Caddyfile.nuc (2026-12-09).

/home-beta/ = Jason only (sign-in + his address; anyone else 403). Files come from /srv/public/wall/beta (index.html,
home.js, home.css, themes/); fonts/, icons/, scenes/ and his me.json are the live ones, so beta shows real data.
Also: /home/beta/* answers 404 inside the /home block, so family cannot open the beta through /home/.
Run on the NUC BEFORE copying the beta files (web/public is public). Re-run safe. Then validate + reload.
"""
from pathlib import Path

p = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
t = p.read_text()
MARK = "# --- /home-beta (part 3/7, 2026-12-09)"
BLOCK = MARK + """: the beta of /home with the theme template + picker. Jason only. ---
	redir /home-beta /home-beta/ 308
	handle_path /home-beta/* {
		forward_auth 127.0.0.1:8113 {
			uri /verify
			copy_headers X-Auth-Email
			header_up X-Forwarded-Uri {http.request.orig_uri}
		}
		route {
			@beta_not_jason not header X-Auth-Email user1@example.com
			respond @beta_not_jason "Not available." 403
			@beta_cal path /cal/events
			request_body @beta_cal {
				max_size 8KB
			}
			reverse_proxy @beta_cal 127.0.0.1:8793
			@beta_wx path /wx
			reverse_proxy @beta_wx 127.0.0.1:8793 {
				header_up X-Home-IP {remote_host}
			}
			@beta_writes not method GET HEAD
			respond @beta_writes "Read-only." 405
			respond /cards/* "Not available." 404
			respond /me/* "Not available." 404
			rewrite /me.json /me/{http.request.header.X-Auth-Email}.json
			@beta_own not path /fonts/* /icons/* /scenes/* /me/*
			rewrite @beta_own /beta{path}
			header Content-Security-Policy "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
			header Cache-Control "no-store, private"
			root * /srv/public/wall
			file_server {
				hide .*
			}
		}
	}

"""
if MARK in t:
    print("already there")
else:
    anchor = "\thandle_path /home/* {\n"
    assert t.count(anchor) == 1, t.count(anchor)
    t = t.replace(anchor, "\t" + BLOCK + anchor)
    old = '\t\t\trespond /cards/* "Not available." 404\n\t\t\trespond /me/* "Not available." 404\n\t\t\trewrite /me.json /me/{http.request.header.X-Auth-Email}.json\n\t\t\theader /me/* Cache-Control'
    assert t.count(old) == 1, ("home block", t.count(old))
    t = t.replace(old, '\t\t\trespond /beta/* "Not available." 404   # 12-09: the beta is Jason-only at /home-beta/\n' + old)
    p.write_text(t)
    print("added")
