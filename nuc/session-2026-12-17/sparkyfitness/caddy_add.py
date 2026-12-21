"""Add the fitness.example.com block after the tor block in Caddyfile.nuc (in place: the file is inode bind-mounted)."""
import pathlib
import shutil

F = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
shutil.copy2(F, pathlib.Path.home() / "archive/2026-12-17/Caddyfile.nuc.before-fitness")
BLOCK = """
# 2026-12-17: SparkyFitness (workouts + food log) at fitness.example.com -> 127.0.0.1:3004.
# Same gate as tor: sign-in + admin_only (Jason only for now; widen with a grant later). The app has its own login too.
http://fitness.example.com:8545 {
\tbind 127.0.0.1
\theader X-Robots-Tag "noindex, nofollow"
\theader -Server
\thandle /__sso* {
\t\treverse_proxy 127.0.0.1:8113 {
\t\t\theader_up X-Forwarded-Host {host}
\t\t}
\t}
\thandle {
\t\tforward_auth 127.0.0.1:8113 {
\t\t\turi /verify
\t\t\tcopy_headers X-Auth-Email X-Auth-Level
\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}
\t\t\theader_up X-Forwarded-Host {host}
\t\t\theader_up X-Forwarded-Method {method}
\t\t}
\t\timport admin_only
\t\treverse_proxy 127.0.0.1:3004
\t}
}
"""
t = F.read_text()
if "fitness.example.com:8545" not in t:
    anchor = "\t\treverse_proxy 127.0.0.1:3011\n\t}\n}\n"
    i = t.index(anchor) + len(anchor)
    t = t[:i] + BLOCK + t[i:]
    with open(F, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()
print("ok")
