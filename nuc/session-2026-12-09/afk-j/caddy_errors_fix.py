"""afk run j, 2026-12-09: fix the 404 page CSP quotes + add the "resting" page for 502/503/504 (ticket 594).

The afk-i edit lost the single quotes in the 404 CSP (default-src none; style-src self ...): unquoted, `self` and
`none` are read as HOST names, so the page's own stylesheet was blocked. Edits Caddyfile.nuc IN PLACE (caddy-nuc
follows the inode: open r+, truncate), after a backup in ~/backups/afk-j-20261209/.
"""
import pathlib
import shutil

P = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
B = pathlib.Path.home() / "backups/afk-j-20261209"
B.mkdir(parents=True, exist_ok=True)
shutil.copy2(P, B / "Caddyfile.nuc.pre-resting")

CSP_BAD = ('header Content-Security-Policy "default-src none; style-src self; font-src self; img-src self; '
           'base-uri none; form-action none; frame-ancestors self; object-src none"')
CSP_OK = ("header Content-Security-Policy \"default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
          "base-uri 'none'; form-action 'none'; frame-ancestors 'self'; object-src 'none'\"")

s = P.read_text(encoding="utf-8")
assert s.count(CSP_BAD) == 1, s.count(CSP_BAD)
s = s.replace(CSP_BAD, CSP_OK)

anchor = "\t\tfile_server\n\t}\n\timport common\n"
assert s.count(anchor) == 1, s.count(anchor)
resting = (
    "\t\tfile_server\n\t}\n"
    "\t# 2026-12-09 (P2-UI-page-found-part-down-page-people): an app that is stopped or unreachable gave Caddy's\n"
    "\t# EMPTY 502/503/504. Same status, now web/public/resting.html (\"This part is resting\"). Only proxy errors\n"
    "\t# land here; an app's own error page and the `respond ... 503` lines are not touched.\n"
    "\thandle_errors 502 503 504 {\n"
    "\t\troot * /srv/public\n"
    "\t\trewrite * /resting.html\n"
    "\t\theader Cache-Control \"no-store\"\n"
    "\t\t" + CSP_OK + "\n"
    "\t\tfile_server\n"
    "\t}\n"
    "\timport common\n"
)
s = s.replace(anchor, resting)

with open(P, "r+", encoding="utf-8") as f:
    f.seek(0)
    f.write(s)
    f.truncate()
print("edited in place")
