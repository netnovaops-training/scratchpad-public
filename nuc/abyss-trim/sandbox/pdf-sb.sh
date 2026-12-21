#!/usr/bin/env bash
# pdf-sb.sh - Abyss PDF.js sandbox (2026-11-24) on the NUC. Never touches live: no file under ~/nuc-homelab
# changes, no live image is retagged, compose project abysspdf-sb only.
#
#   bash ~/sandbox/abyss-pdf/pdf-sb.sh test   build the Abyss test image, run the 5 server suites (incl. test_pdf.py)
#   bash ~/sandbox/abyss-pdf/pdf-sb.sh up     + the compose stack (Abyss + Caddy on 127.0.0.1:18344)
#   bash ~/sandbox/abyss-pdf/pdf-sb.sh down   stop + remove the stack and images, run folder + sb.env to the trash
#
# Layout: ~/sandbox/abyss-pdf/{abyss/ (the app), pdf-sb.sh, compose.pdf.yml, Caddyfile.sandbox}.
# Secrets: sb.env is made here with openssl rand (mode 600) and never printed.
set -euo pipefail
SB=~/sandbox/abyss-pdf; RUN=$SB/run; P=abysspdf-sb
cd "$SB"
dc() { docker compose -p $P -f compose.pdf.yml --env-file sb.env "$@"; }

if [ "${1:-}" = down ]; then
  [ -f sb.env ] && dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker rmi abysspdf-sb-abyss abysspdf-sb-test >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  [ -f sb.env ] && trash-put sb.env
  echo "sandbox down (run folder + sb.env in the trash)"; exit 0
fi

echo "1 Abyss test image: test_abyss.py + test_album.py + test_share.py + test_trim.py + test_pdf.py"
docker build -q --target test -t abysspdf-sb-test abyss >/dev/null
for t in test_abyss.py test_album.py test_share.py test_trim.py test_pdf.py; do
  out=$(docker run --rm abysspdf-sb-test python $t 2>&1 || true)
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
  a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18344/healthz || true)
  [ "$a" = 200 ] && break; sleep 1
done
js=$(curl -s -o /dev/null -w '%{http_code} %{content_type}' http://127.0.0.1:18344/static/pdfworker.js)
echo "    abyss /healthz $a, /static/pdfworker.js $js"
echo "SANDBOX UP: 127.0.0.1:18344 (Abyss). Live NOT touched."
