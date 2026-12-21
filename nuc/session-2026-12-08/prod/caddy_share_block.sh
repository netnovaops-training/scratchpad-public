#!/usr/bin/env bash
# Part 4/5 (2026-12-08): add the public, UNGATED /ticket-pdf/* route (ticket share links -> pdf_share.py; /s/ is the recipe app 127.0.0.1:8789) to
# site_main in Caddyfile.nuc. Edits the bind-mounted file IN PLACE (same inode), validates, reloads, then diffs statuses:
# gated pages must still answer 303 and /ticket-pdf/<junk> must answer 404 from pdf_share. Any miss -> put the backup back
# (in place) and reload. Run on the NUC.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/backups/learning-src-20261208-prod/Caddyfile.nuc.pre-share
grep -q "handle /ticket-pdf/\*" "$F" && { echo "already there"; exit 0; }
cp -p "$F" "$B"
python3 - "$F" <<'PY'
import sys
f = sys.argv[1]
s = open(f).read()
anchor = "\thandle /game/api/* {"
assert s.count(anchor) == 1, "anchor"
block = ("\t# 2026-12-08 ticket share links: PUBLIC on purpose (no forward_auth). pdf_share.py answers only /ticket-pdf/<token>\n"
         "\t# (404 unknown, 410 ended). Undo: ~/backups/learning-src-20261208-prod/Caddyfile.nuc.pre-share, reload.\n"
         "\thandle /s/* {\n\t\treverse_proxy 127.0.0.1:8789\n\t}\n")
with open(f, "r+") as fh:          # same inode: the container's single-file bind mount keeps seeing it
    fh.seek(0); fh.write(s.replace(anchor, block + anchor, 1)); fh.truncate()
PY
st() { curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$1"; }
rollback() { python3 -c "import sys;d=open(sys.argv[1]).read();fh=open(sys.argv[2],'r+');fh.write(d);fh.truncate()" "$B" "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1; echo "ROLLED BACK: $1"; exit 1; }
docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 || rollback "validate failed"
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || rollback "reload failed"
sleep 2
S=https://example.com
for p in /tickets/ /tickets/old/ /tickets/api/ticket/1169; do   # (/todo/ is 404 before this change too)
  c=$(st "$S$p"); echo "$p $c"; [ "$c" = 303 ] || rollback "$p gave $c, want 303"
done
c=$(st "$S/ticket-pdf/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"); echo "/ticket-pdf/junk $c"; [ "$c" = 404 ] || rollback "/ticket-pdf/junk gave $c"
c=$(st "$S/ticket-pdf/"); echo "/ticket-pdf/ $c"; [ "$c" = 404 ] || rollback "/ticket-pdf/ gave $c"
c=$(st "$S/s/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"); echo "/s/ recipe app $c (was 404 before)"; [ "$c" = 404 ] || rollback "/s/ recipe app changed: $c"
c=$(st "$S/"); echo "/ $c"
echo "OK"
