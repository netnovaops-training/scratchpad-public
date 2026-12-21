#!/usr/bin/env bash
# sb.sh - Abyss TRIMMER sandbox (2026-11-24, T0999) on the NUC. Never touches live: no file under ~/nuc-homelab
# changes, no live image is retagged, compose project abysstrim-sb only.
#
#   bash ~/sandbox/abyss-trim/sb.sh test   build the Abyss test image, run test_abyss.py + test_album.py + test_share.py + test_trim.py
#   bash ~/sandbox/abyss-trim/sb.sh up     + the compose stack (Abyss + Caddy on 127.0.0.1:18343)
#   bash ~/sandbox/abyss-trim/sb.sh down   stop + remove the stack and images, run folder + sb.env to the trash
#
# Secrets: sb.env is made here with openssl rand (mode 600) and never printed.
set -euo pipefail
SB=~/sandbox/abyss-trim; RUN=$SB/run; P=abysstrim-sb
cd "$SB"
dc() { docker compose -p $P -f compose.sandbox.yml --env-file sb.env "$@"; }

if [ "${1:-}" = down ]; then
  [ -f sb.env ] && dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker rmi abysstrim-sb-abyss abysstrim-sb-test >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  [ -f sb.env ] && trash-put sb.env
  echo "sandbox down (run folder + sb.env in the trash)"; exit 0
fi

echo "1 strip CRLF from the copied sources"
find abyss -type f \( -name '*.py' -o -name '*.js' -o -name '*.html' -o -name '*.css' -o -name '*.txt' -o -name 'Dockerfile' -o -name '*.sh' \) -exec sed -i 's/\r$//' {} +
sed -i 's/\r$//' compose.sandbox.yml Caddyfile.sandbox

echo "2 Abyss test image: test_abyss.py + test_album.py + test_share.py + test_trim.py"
docker build -q --target test -t abysstrim-sb-test abyss >/dev/null
for t in test_abyss.py test_album.py test_share.py test_trim.py; do
  out=$(docker run --rm abysstrim-sb-test python $t 2>&1 || true)
  echo "    $t: $(echo "$out" | grep -c '^PASS') pass, $(echo "$out" | grep -c '^FAIL') fail, last: $(echo "$out" | tail -1)"
  echo "$out" | grep '^FAIL' | sed 's/^/      /' || true
done
[ "${1:-}" = test ] && exit 0

echo "3 stack up"
[ -d "$RUN" ] && trash-put "$RUN"
mkdir -p "$RUN/data"; chmod 700 "$RUN" "$RUN/data"          # the NUC user is uid 1000, like the container
if [ ! -f sb.env ]; then
  (umask 077; printf 'ABYSS_PROXY_SECRET=%s\n' "$(openssl rand -hex 24)" > sb.env)
fi
dc up -d --build >/dev/null
for i in $(seq 1 60); do
  a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18343/healthz || true)
  [ "$a" = 200 ] && break; sleep 1
done
nw=$(curl -s -o /dev/null -w '%{http_code}' -H 'X-Auth-Email: pw@example.test' http://127.0.0.1:18343/new)
an=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data-binary x http://127.0.0.1:18343/api/trim/save)
echo "    abyss /healthz $a, /new admin $nw (want 200), /api/trim/save anon $an (want 403)"
echo "SANDBOX UP: 127.0.0.1:18343 (Abyss). Live NOT touched."
