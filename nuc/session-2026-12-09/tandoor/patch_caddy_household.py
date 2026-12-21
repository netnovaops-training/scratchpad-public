# 2026-12-09 Jason picked "Automatic" for Tandoor sign-in. Edits ~/nuc-homelab/web/Caddyfile.nuc IN PLACE (caddy-nuc
# follows the inode). Backup first: Caddyfile.nuc.bak-household-20261209.
import pathlib, shutil
p = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
s = p.read_text()
T = "\t\t"
old = (T + "@needs_handoff {\n" + T + "\tnot header_regexp Cookie \"sessionid=\"\n" + T + "\tnot path /accounts/*\n"
       + T + "\tmethod GET\n" + T + "\theader Accept *text/html*\n" + T + "}\n"
       + T + "redir @needs_handoff /accounts/oidc/household/login/?process=login&next={uri} 302\n")
new = (T + "# 2026-12-09 (Jason: \"Automatic\"): Tandoor 2.7.9 runs allauth HEADLESS_ONLY, so GET /accounts/oidc/household/login/\n"
       + T + "# is a 404 for everyone (seen 12-09). The sign-in now starts on /__household/ (web/public/tandoor-signin/):\n"
       + T + "# it fetches Tandoor's CSRF cookie and POSTs /_allauth/browser/v1/auth/provider/redirect. /account/* (Tandoor's\n"
       + T + "# own login + sign-in error pages) is left out so a failed sign-in shows Tandoor's message instead of looping.\n"
       + T + "# WAS: not path /accounts/* + redir @needs_handoff /accounts/oidc/household/login/?process=login&next={uri} 302\n"
       + T + "@needs_handoff {\n" + T + "\tnot header_regexp Cookie \"sessionid=\"\n" + T + "\tnot path /accounts/* /account/* /__household/*\n"
       + T + "\tmethod GET\n" + T + "\theader Accept *text/html*\n" + T + "}\n"
       + T + "redir @needs_handoff /__household/?next={uri} 302\n"
       + T + "handle_path /__household/* {\n"
       + T + "\theader Cache-Control \"no-store\"\n"
       + T + "\theader Content-Security-Policy \"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'self' https://example.com; base-uri 'none'; frame-ancestors 'none'\"\n"
       + T + "\troot * /srv/public/tandoor-signin\n" + T + "\tfile_server\n" + T + "}\n")
assert s.count(old) == 1, s.count(old)
shutil.copy2(p, str(p) + ".bak-household-20261209")
with open(p, "r+") as f:
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
print("edited")
