"""G3 security fix (2026-12-13, ticket P1-SEC-security-fix-g3-main-site-security).

ZAP baseline on example.com found:
  * /g/, /portfolio, /privacy: no CSP, no Permissions-Policy, no COOP/CORP.
  * 404 and 502/503/504 error pages: no HSTS / nosniff (handle_errors skips the site `header` block).
  * / : no COOP/CORP.
This adds them. Page CSPs go in as Content-Security-Policy-Report-Only first (mode "report");
after a browser check shows no violations, run again with "enforce" to switch the same policy on.

Edits ~/nuc-homelab/web/Caddyfile.nuc IN PLACE (r+ / truncate keeps the inode: caddy-nuc
bind-mounts the single file and would keep reading a replaced file's old inode).
Idempotent per step. Usage on the NUC:
  python3 g3_caddy_headers_patch.py ~/nuc-homelab/web/Caddyfile.nuc report|enforce
"""
import sys

path, mode = sys.argv[1], sys.argv[2]
assert mode in ("report", "enforce")

ERR_HDR = ('\t\theader {\n'
           '\t\t\tStrict-Transport-Security "max-age=31536000; includeSubDomains"\n'
           '\t\t\tX-Content-Type-Options "nosniff"\n'
           '\t\t\tReferrer-Policy "strict-origin-when-cross-origin"\n'
           '\t\t}\n')
PP = 'camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()'
BASE = ("default-src 'none'; script-src 'self'; img-src 'self' data:; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'self'; object-src 'none'")
CSP = {
    "g": BASE + "; style-src 'self'; font-src 'self'",
    "portfolio": BASE.replace("img-src 'self' data:", "img-src 'self' data: https:")
    + "; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com",
    "privacy": BASE + "; style-src 'self' 'unsafe-inline'; font-src 'self'",
}
TAG = "# 2026-12-13 G3"


def page_headers(key, indent):
    name = "Content-Security-Policy-Report-Only" if mode == "report" else "Content-Security-Policy"
    t = indent
    return (f'{t}{TAG}: ZAP-flagged headers. Cloudflare injects its own inline script (blocked, harmless).\n'
            f'{t}header {name} "{CSP[key]}"\n'
            f'{t}header Permissions-Policy "{PP}"\n'
            f'{t}header Cross-Origin-Opener-Policy "same-origin"\n'
            f'{t}header Cross-Origin-Resource-Policy "same-site"\n')


s = open(path).read()
changed = 0

# 1. error pages: add the safety headers once per handle_errors block in (site_main).
for anchor in ('\t\trewrite * /404.html\n', '\t\trewrite * /resting.html\n'):
    if s.count(anchor) == 1 and ERR_HDR not in s.split(anchor)[1][:400]:
        s = s.replace(anchor, anchor + ERR_HDR)
        changed += 1

# 2. pages: insert after the opening line of each handle (or swap Report-Only -> enforced).
opens = {
    "g": '\thandle_path /g/* {\n',
    "portfolio": '\thandle /portfolio* {\n',
    "privacy": '\thandle /privacy* {\n',
}
for key, line in opens.items():
    assert s.count(line) == 1, f"{key}: opening line not found exactly once"
    i = s.index(line) + len(line)
    nxt = s[i:i + 900]
    if TAG in nxt:
        if mode == "enforce" and "Content-Security-Policy-Report-Only" in nxt:
            s = s[:i] + nxt.replace("Content-Security-Policy-Report-Only", "Content-Security-Policy", 1) + s[i + 900:]
            changed += 1
        continue
    s = s[:i] + page_headers(key, "\t\t") + s[i:]
    changed += 1

# 3. root: COOP + CORP next to its existing CSP.
root_pp = f'\t\theader Permissions-Policy "{PP}"\n\t\theader Cache-Control "no-cache"\n\t\troot * /srv/public/landing\n'
if s.count(root_pp) == 1:
    s = s.replace(root_pp, f'\t\theader Permissions-Policy "{PP}"\n'
                  '\t\theader Cross-Origin-Opener-Policy "same-origin"\n'
                  '\t\theader Cross-Origin-Resource-Policy "same-site"\n'
                  '\t\theader Cache-Control "no-cache"\n\t\troot * /srv/public/landing\n')
    changed += 1

with open(path, "r+") as f:
    f.seek(0)
    f.write(s)
    f.truncate()
print("changes:", changed)
