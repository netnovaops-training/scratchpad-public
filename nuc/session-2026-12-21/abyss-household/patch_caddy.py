"""patch_caddy.py - site_abyss: household senders for abyss-direct (Jason 12-21) + public icon-32.
In place (r+ / truncate): the Caddyfile is a single-file bind mount. Backup made by the caller."""
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
with open(p, "r+", encoding="utf-8") as f:
    s = f.read()
    def rep(old, new):
        global s
        assert s.count(old) == 1, old[:60]
        s = s.replace(old, new)
    rep("@album_public path /album/manifest.webmanifest /album/icon-192.png /album/icon-512.png",
        "@album_public path /album/manifest.webmanifest /album/icon-32.png /album/icon-192.png /album/icon-512.png")
    gate = """		forward_auth 127.0.0.1:8113 {
			uri /verify
			copy_headers X-Auth-Email X-Auth-Level
			header_up X-Forwarded-Uri {http.request.orig_uri}
			header_up X-Forwarded-Host {host}
			header_up X-Forwarded-Method {method}
		}
"""
    rep("""	handle /api/dsend* {
""" + gate + """		import admin_only
		reverse_proxy 127.0.0.1:8310 {
			header_up X-Abyss-Proxy {env.ABYSS_PROXY_SECRET}
		}
	}
	@direct_public path /d/* /api/d/*
	handle @direct_public {
		reverse_proxy 127.0.0.1:8310 {
			header_up X-Abyss-Proxy {env.ABYSS_PROXY_SECRET}
		}
	}
""", """	# Jason 12-21: any household (SSO) account may send, so no admin_only on the sender routes.
	@direct_send path /api/dsend* /d/send
	handle @direct_send {
""" + gate + """		reverse_proxy 127.0.0.1:8310 {
			header_up X-Abyss-Proxy {env.ABYSS_PROXY_SECRET}
		}
	}
	@direct_public {
		path /d/* /api/d/*
		not path /d/send
	}
	handle @direct_public {
		reverse_proxy 127.0.0.1:8310 {
			header_up X-Abyss-Proxy {env.ABYSS_PROXY_SECRET}
			header_up -X-Auth-Email
			header_up -X-Auth-Level
		}
	}
""")
    f.seek(0); f.write(s); f.truncate()
print("caddy patched")
