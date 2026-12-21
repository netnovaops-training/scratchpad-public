#!/bin/sh
# apply_beta_redirect.sh - afk (d) 2026-12-09, NOT run (live Caddy change needs Jason's OK).
# Why: after /home-beta was removed, Jason's phone kept polling /home-beta/net.json and got 404s; old bookmarks
# show "Not found". This sends every /home-beta link to /home/. Run on the NUC: sh apply_beta_redirect.sh
set -e
F=$HOME/nuc-homelab/web/Caddyfile.nuc
cp -a "$F" "$HOME/nuc-homelab/web/Caddyfile.nuc.bak-betaredir-$(date +%Y%m%d-%H%M%S)"
python3 - <<'PY'
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p).read()
old = "\t# /home-beta removed 2026-12-09 (Jason: \"There should be no beta home\"); /home is the only page.\n"
assert s.count(old) == 1, "anchor line not found"
new = old + "\t# old /home-beta bookmarks land on /home (phone kept polling /home-beta/net.json after the removal)\n\tredir /home-beta /home/ 308\n\tredir /home-beta/* /home/ 308\n"
with open(p, "r+") as f:   # in place: caddy-nuc follows the inode
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
PY
docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
for u in /home-beta /home-beta/net.json /home/; do printf '%s %s\n' "$u" "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "https://example.com$u")"; done
