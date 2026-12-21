#!/usr/bin/env bash
# sb.sh - Abyss OWNER PIN sandbox (2026-11-24, folder keyring2): /album/ + /shares without the Novashare keyring.
# Never touches live: a fresh COPY of ~/nuc-homelab/abyss, patched by src/patch_abyss.py. No Novashare needed.
#
#   bash ~/sandbox/keyring2/sb.sh test   unit tests (test_abyss, test_album, test_managed, test_ownerpin)
#   bash ~/sandbox/keyring2/sb.sh up     + the stack: 127.0.0.1:18341 Abyss
#   bash ~/sandbox/keyring2/sb.sh down
# Secrets: sb.env made with openssl rand (mode 600), never printed; drop.toml has a fake person only.
set -euo pipefail
SB=~/sandbox/abyss-t1027; P=keyring2-sb   # T1027 copy: source is $SB/new (patched), not live
cd "$SB"
dc() { docker compose -p $P -f compose.yml --env-file sb.env "$@"; }

if [ "${1:-}" = down ]; then
  [ -f sb.env ] && dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker rmi keyring2-sb-abyss keyring2-sb-intake keyring2-sb-test >/dev/null 2>&1 || true
  echo "sandbox down"; exit 0
fi

echo "1 fresh copy of live Abyss + patch"
[ -d abyss ] && trash-put abyss
cp -a "$SB/new" abyss
find src -type f \( -name '*.py' -o -name '*.js' -o -name '*.sh' \) -exec sed -i 's/\r$//' {} +
: # T1027: patch_abyss.py skipped; live already has it (src ownerpin.py/.js cmp-identical to live 2026-11-26) and its text now differs at the pinBtn lines

echo "3 Abyss unit tests"
docker build -q --target test -t keyring2-sb-test abyss >/dev/null
for t in test_abyss.py test_album.py test_managed.py test_share.py test_ownerpin.py test_noend.py test_finddup.py; do
  out=$(docker run --rm keyring2-sb-test python $t 2>&1 || true)
  echo "    $t: $(echo "$out" | grep -c '^PASS') pass, $(echo "$out" | grep -c '^FAIL') fail, last: $(echo "$out" | tail -1)"
  echo "$out" | grep '^FAIL' | sed 's/^/      /' || true
done
[ "${1:-}" = test ] && exit 0

echo "4 stack up"
if [ ! -f sb.env ]; then
  (umask 077; printf 'ABYSS_PROXY_SECRET=%s\nSB_DROP_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > sb.env)
fi
dc up -d --build --force-recreate >/dev/null
for i in $(seq 1 60); do
  a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18341/healthz || true)
  [ "$a" = 200 ] && break; sleep 1
done
al=$(curl -s -o /dev/null -w '%{http_code}' -H 'X-Auth-Email: pw@example.test' http://127.0.0.1:18341/album/)
echo "    abyss $a, /album/ admin $al"
echo "SANDBOX UP: 127.0.0.1:18341 (Abyss). Live NOT touched."
