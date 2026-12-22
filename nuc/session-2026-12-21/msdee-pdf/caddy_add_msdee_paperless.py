"""caddy_add_msdee_paperless.py (2026-12-21, ticket 1413): add /paperless to the site_printdammit block, IN PLACE
(r+ / truncate: Caddyfile.nuc is a single-file bind mount; a new inode would leave caddy-nuc on the old file)."""
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p).read()
i = s.index("(site_printdammit) {")
anchor = "\tredir /auth /auth/ 308\n"
j = s.index(anchor, i)
block = """\t# /paperless (2026-12-21, ticket 1413): Mom's own Paperless on pat (100.64.0.16:8000, host network, ufw lets
\t# only tailscale0 in). Same gate as the app: household sign-in, then only Jason + Mom. Paperless keeps its own
\t# login on top (admin in Pass "API keys / Paperless msdee admin"). It runs under /paperless itself
\t# (PAPERLESS_FORCE_SCRIPT_NAME), so handle, not handle_path.
\thandle /paperless* {
\t\tforward_auth 127.0.0.1:8113 {
\t\t\turi /verify
\t\t\tcopy_headers X-Auth-Email
\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}
\t\t}
\t\t@pl_not_mom_or_jason {
\t\t\tnot header_regexp X-Auth-Email ^(user@pm\\.me|user20@example.com\\.com|user21@example.com\\.com)$
\t\t}
\t\trespond @pl_not_mom_or_jason "Only for Mom and Jason." 403
\t\theader X-Robots-Tag "noindex, nofollow"
\t\trequest_body {
\t\t\tmax_size 101MB
\t\t}
\t\treverse_proxy http://100.64.0.16:8000 {
\t\t\ttransport http {
\t\t\t\tdial_timeout 5s
\t\t\t\tresponse_header_timeout 120s
\t\t\t}
\t\t}
\t}

"""
assert "handle /paperless*" not in s[i:i + 6000]
with open(p, "r+") as f:
    f.seek(0)
    f.write(s[:j] + block + s[j:])
    f.truncate()
print("edited")
