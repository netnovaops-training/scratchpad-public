#!/bin/bash
# Put /code and /setup behind the household sign-in, same block as /upc (ticket P1-SEC-home-wall-other-private-folders-open,
# answer: "/code and /setup behind sign-in, keep /apps public"). HANDOFF Caddy recipe; auto-rollback if any check is wrong.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc; B=/home/user/archive/2026-12-09/Caddyfile.nuc.before-gate-code-setup
cp -p "$F" "$B" && chmod 600 "$B"
python3 - "$F" <<'PY'
import sys
s = open(sys.argv[1]).read()
anchor = "\t# --- /dl: big files, off this machine, from anywhere"
assert s.count(anchor) == 1
block = ("\t# --- /code and /setup: behind the household sign-in (Jason 12-09 via ticket P1-SEC-home-wall-other-private-folders-open)\n"
         "\t# /code renders docker-compose.yml, the Caddyfile and service code; /setup is the bot setup page. Same gate as /upc.\n"
         "\tredir /code /code/ 308\n\tredir /setup /setup/ 308\n\t@codesetup path /code/* /setup/*\n\thandle @codesetup {\n"
         "\t\tforward_auth 127.0.0.1:8113 {\n\t\t\turi /verify\n\t\t\tcopy_headers X-Auth-Email\n"
         "\t\t\theader_up X-Forwarded-Uri {http.request.orig_uri}\n\t\t}\n\t\troot * /srv/public\n\t\tfile_server\n\t}\n\n")
open("/tmp/Caddyfile.new", "w").write(s.replace(anchor, block + anchor))
PY
docker cp /tmp/Caddyfile.new caddy-nuc:/tmp/Caddyfile.check && docker exec caddy-nuc caddy validate --config /tmp/Caddyfile.check --adapter caddyfile >/dev/null 2>&1 || { echo VALIDATE-FAILED; exit 1; }
st() { for p in code/ setup/ code/web__Caddyfile.html apps/ upc/ "" home/; do printf "%s=%s " "$p" "$(curl -s -o /dev/null -w %{http_code} https://example.com/$p)"; done; echo; }
echo "before: $(st)"
cat /tmp/Caddyfile.new > "$F"
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1
sleep 2; A=$(st); echo "after:  $A"
case "$A" in *"code/=303 setup/=303 code/web__Caddyfile.html=303 apps/=200 upc/=303 =200"*) echo OK;;
  *) cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; echo "ROLLED BACK";; esac
