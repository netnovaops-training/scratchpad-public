"""12-21 AFK: until Jason OKs the how-to video/PDF and sends Mom her links, keep the old household sign-in working
beside the device links: a request WITH a pd_dev cookie (or /d/ link) uses the device check, every other request the
old SSO exactly as before. In place (r+). Remove the SSO half when Mom has her links (see README)."""
from pathlib import Path
p = Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = p.read_text()
i = s.index("(site_printdammit) {"); j = s.index("\n}\n", i) + 3
blk = s[i:j]
assert "pd_dev" not in blk, "already done"
sso = '''	# 12-21 bridge period: devices without a link still use the household sign-in (until Mom has her links)
	handle /__sso* {
		reverse_proxy 127.0.0.1:8113 {
			header_up X-Forwarded-Host {host}
		}
	}
	redir /auth /auth/ 308
	handle_path /auth/* {
		@auth_xsite {
			method POST
			header Sec-Fetch-Site cross-site
		}
		respond @auth_xsite "Cross-site form posts are not accepted." 403
		reverse_proxy 127.0.0.1:8113 {
			import appproxy
		}
	}
	@nodev not header_regexp Cookie (^|;\\s*)pd_dev=
'''
blk = blk.replace("\timport common\n", "\timport common\n" + sso, 1)
# the two gated handles: SSO when no device cookie, device check otherwise (handle blocks are exclusive, first match)
def dual(b, path_matcher):
    return b
old_pl = blk[blk.index("\thandle /paperless* {"):blk.index("\n\t}\n", blk.index("\thandle /paperless* {")) + 4]
sso_pl = old_pl.replace("\thandle /paperless* {", "\t@pl_nodev {\n\t\tpath /paperless*\n\t\tnot header_regexp Cookie (^|;\\s*)pd_dev=\n\t}\n\thandle @pl_nodev {", 1) \
    .replace("forward_auth http://100.64.0.16:8790 {\n\t\t\turi /api/device/verify\n\t\t\tcopy_headers X-Auth-Email\n",
             "forward_auth 127.0.0.1:8113 {\n\t\t\turi /verify\n\t\t\tcopy_headers X-Auth-Email\n\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}\n", 1) \
    .replace("@pl_not_mom_or_jason", "@pl2_not_mom_or_jason")
blk = blk.replace(old_pl, sso_pl + "\n" + old_pl, 1)
k = blk.rindex("\thandle {")
old_main = blk[k:blk.rindex("\n}\n") + 1]
sso_main = old_main.replace("\thandle {", "\thandle @nodev {", 1) \
    .replace("forward_auth http://100.64.0.16:8790 {\n\t\t\turi /api/device/verify\n\t\t\tcopy_headers X-Auth-Email\n",
             "forward_auth 127.0.0.1:8113 {\n\t\t\turi /verify\n\t\t\tcopy_headers X-Auth-Email\n\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}\n", 1) \
    .replace("@not_mom_or_jason", "@sso_not_mom_or_jason")
blk = blk[:k] + sso_main + "\n" + old_main + blk[blk.rindex("\n}\n") + 1:]
s = s[:i] + blk + s[j:]
with open(p, "r+") as f:
    f.seek(0); f.write(s); f.truncate()
print("written")
