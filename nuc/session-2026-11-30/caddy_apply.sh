#!/bin/bash
# caddy_apply.sh /tmp/Caddyfile.new - validate a candidate NUC Caddyfile, install it keeping the bind-mount inode,
# reload. HANDOFF Caddy recipe steps 3-5. Stops at the first failure (nothing installed if validate fails).
# 2026-11-30 session (T1114). OUTCOME: used for the 8549 gate add and the old-name removal.
set -euo pipefail
new="$1"
docker cp "$new" caddy-nuc:/tmp/Caddyfile.check
docker exec caddy-nuc caddy validate --config /tmp/Caddyfile.check --adapter caddyfile 2>&1 | tail -1
cat "$new" > /home/user/nuc-homelab/web/Caddyfile.nuc
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | tail -1
echo "installed + reloaded"
