"""Caddy edits for fixes4 items 1 and 2 (2026-11-24). Reads ~/nuc-homelab/web/Caddyfile.nuc,
writes /tmp/Caddyfile.new for validation; installing is a separate step (cat > keeps the inode)."""
import os
src = os.path.expanduser("~/nuc-homelab/web/Caddyfile.nuc")
s = open(src).read()

old = '\t\trespond @grafana_not_jason "Not available." 403\n'
new = old + ('\t\t# 2026-11-24 (fixes4): the shared admin gate too, so /grafana follows the same rule as\n'
             '\t\t# the other admin tools if the Jason-only line above is ever loosened.\n'
             '\t\timport admin_only\n')
assert s.count(old) == 1
s = s.replace(old, new)

old = 'abyss.home.example.net:8543 {\n\theader X-Robots-Tag "noindex, nofollow"\n'
new = old + ('\t# 2026-11-24 (fixes4): the bare root answered {"detail":"Not Found"} (the app has no "/").\n'
             '\t# "Open Abyss" on the home card lands here, so send exactly / to the album (admin; signed-out\n'
             '\t# visitors get the sign-in page from the /album handle below).\n'
             '\tredir / /album/ 302\n')
assert s.count(old) == 1
s = s.replace(old, new)
open("/tmp/Caddyfile.new", "w").write(s)
print("wrote /tmp/Caddyfile.new")
