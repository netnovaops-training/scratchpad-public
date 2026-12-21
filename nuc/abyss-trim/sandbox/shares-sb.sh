#!/usr/bin/env bash
# shares-sb.sh - Abyss managed shares sandbox (2026-11-24) on the NUC. Never touches live: no file under ~/nuc-homelab
# changes, no live image is retagged, compose project abyssshares-sb only.
#
#   bash ~/sandbox/abyss-shares/shares-sb.sh test   build the Abyss test image, run the 6 server suites (incl. test_managed.py)
#   bash ~/sandbox/abyss-shares/shares-sb.sh up     + the compose stack (Abyss + Caddy on 127.0.0.1:18347)
#   bash ~/sandbox/abyss-shares/shares-sb.sh down   stop + remove the stack and images, run folder + sb.env to the trash
#
# Layout: ~/sandbox/abyss-shares/{abyss/ (the app), shares-sb.sh, compose.shares.yml, Caddyfile.sandbox}.
# Secrets: sb.env is made here with openssl rand (mode 600) and never printed.
set -euo pipefail
SB=~/sandbox/abyss-shares; RUN=$SB/run; P=abyssshares-sb
cd "$SB"
dc() { docker compose -p $P -f compose.shares.yml --env-file sb.env "$@"; }

if [ "${1:-}" = down ]; then
  [ -f sb.env ] && dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker rmi abyssshares-sb-abyss abyssshares-sb-test >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  [ -f sb.env ] && trash-put sb.env
  echo "sandbox down (run folder + sb.env in the trash)"; exit 0
fi

echo "1 Abyss test image: test_abyss.py + test_album.py + test_share.py + test_trim.py + test_pdf.py + test_managed.py"
docker build -q --target test -t abyssshares-sb-test abyss >/dev/null
for t in test_abyss.py test_album.py test_share.py test_trim.py test_pdf.py test_managed.py; do
  out=$(docker run --rm abyssshares-sb-test python $t 2>&1 || true)
  echo "    $t: $(echo "$out" | grep -c '^PASS') pass, $(echo "$out" | grep -c '^FAIL') fail, last: $(echo "$out" | tail -1)"
  echo "$out" | grep '^FAIL' | sed 's/^/      /' || true
done
[ "${1:-}" = test ] && exit 0

echo "2 stack up"
[ -d "$RUN" ] && trash-put "$RUN"
mkdir -p "$RUN/data"; chmod 700 "$RUN" "$RUN/data"          # the NUC user is uid 1000, like the container
if [ ! -f sb.env ]; then
  (umask 077; printf 'ABYSS_PROXY_SECRET=%s\n' "$(openssl rand -hex 24)" > sb.env)
fi
dc up -d --build >/dev/null
for i in $(seq 1 60); do
  a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18347/healthz || true)
  [ "$a" = 200 ] && break; sleep 1
done
js=$(curl -s -o /dev/null -w '%{http_code} %{content_type}' http://127.0.0.1:18347/static/shares.js)
echo "    abyss /healthz $a, /static/shares.js $js"
echo "SANDBOX UP: 127.0.0.1:18347 (Abyss). Live NOT touched."
