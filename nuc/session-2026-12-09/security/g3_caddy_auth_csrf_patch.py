"""G3 security fix part 2 (2026-12-13): CSRF guard for the sign-in forms (/auth/ signin, forgot, link).

ZAP flagged 3 forms with no anti-CSRF token. The session cookie is already SameSite=Lax (auth
main.rs:801), so other sites cannot act AS a signed-in person; what is left is a foreign page
posting the sign-in / forgot forms (login CSRF, email spam). Every current browser sends
Sec-Fetch-Site; a POST marked "cross-site" is refused with 403 before it reaches the auth service.
Same-site posts, and clients that send no Sec-Fetch-Site (curl, scripts), are unchanged.
In-place edit (keeps the inode caddy-nuc reads). Idempotent.
Usage on the NUC: python3 g3_caddy_auth_csrf_patch.py ~/nuc-homelab/web/Caddyfile.nuc
"""
import sys

path = sys.argv[1]
s = open(path).read()
anchor = "\thandle_path /auth/* {\n\t\treverse_proxy 127.0.0.1:8113 {\n"
guard = ("\thandle_path /auth/* {\n"
         "\t\t# 2026-12-13 G3: refuse cross-site form posts (CSRF); see g3_caddy_auth_csrf_patch.py\n"
         "\t\t@auth_xsite {\n"
         "\t\t\tmethod POST\n"
         "\t\t\theader Sec-Fetch-Site cross-site\n"
         "\t\t}\n"
         "\t\trespond @auth_xsite \"Cross-site form posts are not accepted.\" 403\n"
         "\t\treverse_proxy 127.0.0.1:8113 {\n")
if "@auth_xsite" in s:
    print("already patched")
    sys.exit(0)
# Every live site block that serves /auth/* gets the guard (4 on 2026-12-13); the "# \thandle_path"
# copies are commented-out old blocks and are left alone (the line-start check skips them).
import re
s, n = re.subn(r"(?m)^" + re.escape(anchor), guard, s)
if n == 0:
    sys.exit("anchor not found; not changed")
print("blocks guarded:", n)
with open(path, "r+") as f:
    f.seek(0)
    f.write(s)
    f.truncate()
print("patched")
