#!/usr/bin/env bash
# status_all.sh OUT - HTTP status of every public .com host and a few paths, through the NUC Caddy tunnel port
# (127.0.0.1:8545, what cloudflared uses). T1111/T1115 (2026-11-30): run before and after a port change, then
# `diff before after` must be empty. Signed-out requests: a gated page gives 302/401, an open one 200.
# OUTCOME: see T1115 Review in TODO-ALL.md.
set -u
out="$1"
hosts=$(grep -oE '^http://[a-z0-9.-]*example.com:8545' /home/user/nuc-homelab/web/Caddyfile.nuc | sed -E 's#^http://|:8545$##g' | sort -u)
: > "$out"
for h in $hosts; do
  for p in / /paperless/ /find/ /api/health; do
    c=$(curl -s -o /dev/null -m 10 -w '%{http_code}' -H "Host: $h" -H "X-Forwarded-Proto: https" "http://127.0.0.1:8545$p")
    echo "$h$p $c" >> "$out"
  done
done
wc -l < "$out"
