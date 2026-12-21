"""T0057 patch: swap the /welcome proxy-to-PC block in /tmp/Caddyfile.new for a NUC file_server behind sign-in."""
p = "/tmp/Caddyfile.new"
s = open(p).read()
start = s.index("\thandle /welcome* {\n")
end = s.index("\n\t}\n", start) + 4
old = s[start:end]
assert "192.168.1.100" in old and old.count("{") == old.count("}"), old
new = """\t# T0057 2026-11-27: /welcome is served from the NUC folder web/public/welcome (Message Jay guides + streaming card,
\t# new index.html), behind sign-in (any signed-in person; Default a). Before: everything went to the PC, so /welcome
\t# showed the old PC launcher and /welcome/ plus every guide PDF were 404.
\t# Undo: ~/archive/2026-11-27/Caddyfile.nuc.before-t0057, then reload.
\tredir /welcome /welcome/ 308
\thandle /welcome/* {
\t\troute {
\t\t\tforward_auth 127.0.0.1:8113 {
\t\t\t\turi /verify
\t\t\t\tcopy_headers X-Auth-Email
\t\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}
\t\t\t}
\t\t\troot * /srv/public
\t\t\tfile_server
\t\t}
\t}
"""
open(p, "w").write(s[:start] + new + s[end:])
print("replaced", old.count("\n"), "lines")
