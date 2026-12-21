"""afk run j, 2026-12-09 (ticket 1204, Navidrome): browser /api/* calls go through the house sign-in.

After sign-in the Navidrome web page calls /api/* with no token of its own (reverse-proxy auth), but Caddy sent every
/api/* call around forward_auth with X-Auth-Email stripped, so they got 401 and the page fell back to its login form.
Now only /api/* calls that carry Navidrome's own token (X-ND-Authorization, phone apps / a page that already holds a
JWT) skip the gate; tokenless ones go through forward_auth, which adds X-Auth-Email. Edits Caddyfile.nuc in place.
"""
import pathlib
import shutil

P = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
shutil.copy2(P, pathlib.Path.home() / "backups/afk-j-20261209/Caddyfile.nuc.pre-music-api")
old = "\t@nd_selfauth path /rest/* /auth/login /api/*\n"
new = ("\t# 2026-12-09 (ticket 1204): /api/* WITHOUT Navidrome's own token goes through the gate below instead, so the\n"
       "\t# signed-in web page gets X-Auth-Email (it was 401ing and showing Navidrome's login form).\n"
       "\t@nd_selfauth {\n"
       "\t\tpath /rest/* /auth/login /api/*\n"
       "\t\tnot expression `{path}.startsWith(\"/api/\") && {header.X-ND-Authorization} == \"\"`\n"
       "\t}\n")
s = P.read_text(encoding="utf-8")
assert s.count(old) == 1
with open(P, "r+", encoding="utf-8") as f:
    f.seek(0)
    f.write(s.replace(old, new))
    f.truncate()
print("edited in place")
