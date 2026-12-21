#!/usr/bin/env bash
# sb.sh - Abyss albums SANDBOX (2026-11-24) on the NUC. Never touches live: no file under ~/nuc-homelab changes, no
# live image is retagged, compose project abyssalbum-sb only.
#
#   bash ~/sandbox/abyss-album/sb.sh test   build the Abyss test image, run test_abyss.py + test_album.py in it
#   bash ~/sandbox/abyss-album/sb.sh up     + a patched COPY of live intake (keyring) and the compose stack
#   bash ~/sandbox/abyss-album/sb.sh down   stop + remove the stack and images, run folder to the trash
#
# Secrets: sb.env is made here with openssl rand (mode 600) and never printed; drop.toml has fake people only.
set -euo pipefail
SB=~/sandbox/abyss-album; RUN=$SB/run; P=abyssalbum-sb
cd "$SB"
dc() { docker compose -p $P -f compose.sandbox.yml --env-file sb.env "$@"; }

if [ "${1:-}" = down ]; then
  [ -f sb.env ] && dc down -v --remove-orphans >/dev/null 2>&1 || true
  docker rmi abyssalbum-sb-abyss abyssalbum-sb-intake abyssalbum-sb-test >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  [ -f sb.env ] && trash-put sb.env
  echo "sandbox down (run folder + sb.env in the trash)"; exit 0
fi

echo "1 strip CRLF from the copied sources"
find abyss novashare-keyring -type f \( -name '*.py' -o -name '*.js' -o -name '*.html' -o -name '*.css' -o -name '*.txt' -o -name 'Dockerfile' -o -name '*.sh' \) -exec sed -i 's/\r$//' {} +
sed -i 's/\r$//' compose.sandbox.yml Caddyfile.sandbox

echo "2 Abyss test image: test_abyss.py + test_album.py"
docker build -q --target test -t abyssalbum-sb-test abyss >/dev/null
for t in test_abyss.py test_album.py; do
  out=$(docker run --rm abyssalbum-sb-test python $t 2>&1 || true)
  echo "    $t: $(echo "$out" | grep -c '^PASS') pass, $(echo "$out" | grep -c '^FAIL') fail, last: $(echo "$out" | tail -1)"
  echo "$out" | grep '^FAIL' | sed 's/^/      /' || true
done
[ "${1:-}" = test ] && exit 0

echo "3 patched copy of live intake + the keyring (live untouched)"
[ -d "$RUN" ] && trash-put "$RUN"
mkdir -p "$RUN/unsorted"; chmod 700 "$RUN"
cp -a ~/nuc-homelab/intake "$RUN/intake"
python3 novashare-keyring/keyring_patch.py "$RUN/intake"
docker build -q -t abyssalbum-sb-intake "$RUN/intake" >/dev/null
cat > "$RUN/drop.toml" <<'TOML'
[brand]
name = "Novashare"
short_name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["jason@example.invalid"]
TOML
if [ ! -f sb.env ]; then
  (umask 077; printf 'ABYSS_PROXY_SECRET=%s\nSB_DROP_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > sb.env)
fi

echo "4 stack up"
dc up -d --build >/dev/null
for i in $(seq 1 60); do
  a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18331/healthz || true)
  n=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18332/devices || true)
  [ "$a" = 200 ] && [ "$n" = 200 ] && break; sleep 1
done
k=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18332/keyring)
al=$(curl -s -o /dev/null -w '%{http_code}' -H 'X-Auth-Email: pw@example.test' http://127.0.0.1:18331/album/)
an=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18331/api/album/list)
echo "    abyss /healthz $a, novashare /devices $n, /keyring $k, /album/ admin $al (want 200), /api/album/list anon $an (want 403)"
echo "SANDBOX UP: 127.0.0.1:18331 (Abyss) + 127.0.0.1:18332 (Novashare). Live NOT touched."
