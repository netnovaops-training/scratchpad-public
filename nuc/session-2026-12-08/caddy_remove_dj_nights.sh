#!/bin/bash
# Remove dj. and nights. site blocks from Caddyfile.nuc (2026-12-08, ticket P2-NET-remove-dj-nights-routes-caddy-dj).
# Edits IN PLACE (file is bind-mounted; a new inode would be invisible to the container). Validates, reloads,
# diffs statuses of other hosts; restores the backup and reloads if anything else changed.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-dj-nights-20261208
HOSTS="dj nights drop abyss www todo status"
st() { for h in $HOSTS; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done; }
cp -p "$F" "$B"
st > /tmp/cad_before.txt
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; L = open(p).read().split("\n")
def cut(start_marker, end_marker):
    s = next(i for i, l in enumerate(L) if start_marker in l) - 1       # the "# ===" line above the header
    assert L[s].startswith("# ===="), L[s]
    e = next(i for i, l in enumerate(L) if end_marker in l and i > s) + 1  # the closing "}"
    assert L[e] == "}", L[e]
    L[s:e + 1] = ["# dj. and nights. (Owncast DJ stream + DJ book): REMOVED 2026-12-08, DJ project dropped (" + start_marker.split()[1] + ")."]
cut("#  dj.home.example.net -- the DJ stream", "import site_dj example.com")
cut("#  nights.home.example.net -- the nights", "import site_nights example.com")
with open(p, "r+") as f:   # same inode
    f.seek(0); f.write("\n".join(L)); f.truncate()
print("edited")
PY
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/cad_val.txt 2>&1; then
  tail -3 /tmp/cad_val.txt; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | tail -1
sleep 3; st > /tmp/cad_after.txt
paste /tmp/cad_before.txt /tmp/cad_after.txt
if ! diff <(grep -v -E "^(dj|nights) " /tmp/cad_before.txt) <(grep -v -E "^(dj|nights) " /tmp/cad_after.txt) >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "OTHER HOSTS CHANGED - rolled back"; exit 1; fi
echo OK
