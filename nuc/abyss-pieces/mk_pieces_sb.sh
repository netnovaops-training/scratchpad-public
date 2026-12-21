#!/usr/bin/env bash
# mk_pieces_sb.sh - T1084 step 3 (autopilot 2026-11-29): make ~/sandbox/abyss-pieces-sb from the abyss-links sandbox.
# Differences from abyss-links: project abysspieces-sb, port 127.0.0.1:18342, subnet 10.251.36.0/24, code from
# ~/sandbox/abyss-pieces, and the sandbox Caddy refuses any request body over 100 MB (413) the way Cloudflare Free
# does on the .com Tunnel, so a one-request 190 MB POST fails here like on the real .com and pieces must pass.
# Never touches live (~/nuc-homelab) or the abyss-links sandbox. Refuses if the target folder already exists.
set -euo pipefail
SRC=~/sandbox/abyss-links; DST=~/sandbox/abyss-pieces-sb
[ -e "$DST" ] && { echo "exists: $DST (not overwritten)"; exit 1; }
mkdir -p "$DST/abyss"
cp -a ~/sandbox/abyss-pieces/. "$DST/abyss/"
cp -p "$SRC/sb.sh" "$SRC/compose.sandbox.yml" "$SRC/Caddyfile.sandbox" "$DST/"
cd "$DST"
sed -i -e 's#SB=~/sandbox/abyss-links#SB=~/sandbox/abyss-pieces-sb#' -e 's#P=abysslinks-sb#P=abysspieces-sb#' \
       -e 's#abysslinks-sb-#abysspieces-sb-#g' -e 's#18341#18342#g' sb.sh
sed -i -e 's#abysslinks-sb#abysspieces-sb#g' -e 's#18341#18342#g' -e 's#10\.251\.35\.#10.251.36.#g' compose.sandbox.yml
# the pieces door must keep the admin header, as live @create will after the swap
sed -i -e 's#/api/owner-pin /api/owner-pin/\*#/api/owner-pin /api/owner-pin/* /api/up /api/up/*#' Caddyfile.sandbox
# Cloudflare Free cap: no request body over 100 MB
# (first try used '#' as the sed delimiter and broke on the '# T1084' comment: "unknown option to s"; now '|')
sed -i -e 's|^:80 {|:80 {\n\t# T1084: like Cloudflare Free on the .com Tunnel, refuse any request body over 100 MB.\n\trequest_body {\n\t\tmax_size 100MB\n\t}|' Caddyfile.sandbox
grep -c '/api/up /api/up/\*' Caddyfile.sandbox
grep -c 'max_size 100MB' Caddyfile.sandbox
grep -c 18342 sb.sh compose.sandbox.yml
echo "made $DST"
