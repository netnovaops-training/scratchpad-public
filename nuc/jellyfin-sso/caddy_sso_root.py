"""Insert the media.* exact-root SSO redirect into Caddyfile.nuc in place (keeps the bind-mount inode)."""
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p).read()
if "@ssoRoot" in s:
    raise SystemExit("already present")
start = s.index("media.home.example.net:8543 {")
anchor = "\theader -Server\n"
i = s.index(anchor, start) + len(anchor)
assert i < s.index("reverse_proxy 192.168.1.86:8096", start)
block = """
	# 2026-11-24 (jellyfin-sso): a browser opening the bare root goes straight to the household
	# SSO start URL instead of Jellyfin's password form. Exact path "/" only, GET, HTML-accepting
	# Mozilla browsers only: /web, /sso, the API and the TV/phone apps (they call /System/... and
	# /web/index.html, never the bare root) are untouched. No loop: the plugin finishes at /web/index.html.
	# Backup: ~/archive/2026-11-24/jellyfin-sso/Caddyfile.nuc. Remove this block to undo.
	@ssoRoot {
		path /
		method GET
		header Accept *text/html*
		header User-Agent *Mozilla*
		not header User-Agent *Jellyfin*
	}
	redir @ssoRoot /sso/OID/start/household 302
"""
s = s[:i] + block + s[i:]
with open(p, "r+") as f:
    f.seek(0)
    f.write(s)
    f.truncate()
print("inserted")
