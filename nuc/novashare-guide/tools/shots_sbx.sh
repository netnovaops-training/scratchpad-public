#!/usr/bin/env bash
# shots_sbx.sh - throw-away sandboxes for the Novashare guide screenshots (2026-11-24). Never touches live.
#
#   bash ~/sandbox/guide-shots/shots_sbx.sh up     Novashare (live image, read-only use) on 127.0.0.1:18392 behind a
#                                                  Caddy door: Jason :18393, Alex :18394 (fake people, example.invalid);
#                                                  Abyss (abyss-trim copy, project guideshots-abyss) on 127.0.0.1:18397
#   bash ~/sandbox/guide-shots/shots_sbx.sh down   stop everything, remove the Abyss image, run folder to the trash
#
# Secrets: the drop key, VAPID key and Abyss proxy secret are random per run in $RUN (mode 600), never printed.
# The live intake image is only run, never retagged or removed.
set -euo pipefail
SB=~/sandbox/guide-shots; RUN=$SB/run
IMG=nuc-homelab-intake:latest; NAME=sbx-guide-nova; PROXY=sbx-guide-nova-proxy; PORT=18392; PJ=18393; PA2=18394
AP=guideshots-abyss

case "${1:-}" in
up)
  docker rm -f $PROXY $NAME >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  mkdir -p "$RUN/unsorted" "$RUN/abyss/run/data"; chmod 700 "$RUN"
  umask 077
  openssl rand -hex 24 > "$RUN/key"
  docker run --rm --entrypoint python $IMG -c 'import base64
from cryptography.hazmat.primitives.asymmetric import ec
k = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, "big")
print(base64.urlsafe_b64encode(k).rstrip(b"=").decode())' | tr -cd 'A-Za-z0-9_-' > "$RUN/vapid"
  printf 'ABYSS_PROXY_SECRET=%s\n' "$(openssl rand -hex 24)" > "$RUN/abyss/sb.env"
  umask 022
  cat > "$RUN/drop.toml" <<'EOF'
[brand]
name = "Novashare"
short_name = "Novashare"
theme = "horizon"
[[person]]
id = "jason"
name = "Jason"
emails = ["jason@example.invalid"]
[[person]]
id = "alex"
name = "Alex"
emails = ["alex@example.invalid"]
EOF
  docker run -d --name $NAME -p 127.0.0.1:$PORT:8100 \
    -e INTAKE_KEY="$(cat "$RUN/key")" -e INTAKE_TOKEN=sbx-token -e INTAKE_ALLOWED_PEERS=127.0.0.1,172.17.0.1 \
    -e INTAKE_EDGE_PEERS=127.0.0.1,172.17.0.1 -e INTAKE_ABYSS_ORIGIN=http://share.example \
    -e INTAKE_MAX_MB=1024 -e LLM_BASE=http://10.255.255.1 -e AUTH_LEVELS_URL=http://10.255.255.1/auth/levels \
    -e GOTENBERG_URL=http://10.255.255.1:3000 -e TMPDIR=/srv/unsorted/.tmp -e VAPID_PRIVATE_KEY="$(cat "$RUN/vapid")" \
    -v "$RUN/drop.toml:/config/drop.toml:ro" -v "$RUN/unsorted:/srv/unsorted" $IMG >/dev/null
  for i in $(seq 1 30); do curl -s -o /dev/null http://127.0.0.1:$PORT/healthz && break; sleep 1; done
  {
    printf '{\n\tadmin off\n\tauto_https off\n}\n'
    for pp in "$PJ jason" "$PA2 alex"; do
      set -- $pp
      printf 'http://:%s {\n\tbind 127.0.0.1\n\treverse_proxy 127.0.0.1:%s {\n' "$1" "$PORT"
      printf '\t\theader_up X-Drop-Key {env.DROP_KEY}\n\t\theader_up X-Auth-Email %s@example.invalid\n' "$2"
      printf '\t\theader_up X-Auth-Level full\n\t\tflush_interval -1\n\t}\n}\n'
    done
  } > "$RUN/Caddyfile"
  docker run -d --name $PROXY --network host -e DROP_KEY="$(cat "$RUN/key")" \
    -v "$RUN/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2.11.4-alpine >/dev/null
  for i in $(seq 1 20); do curl -s -o /dev/null http://127.0.0.1:$PJ/devices && break; sleep 1; done
  echo "    novashare door /devices: $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PJ/devices) (want 200)"
  # Abyss: a copy of the abyss-trim sandbox sources, own project, port, subnet and fake public address
  cp -a ~/sandbox/abyss-trim/abyss "$RUN/abyss/abyss"
  find "$RUN/abyss/abyss" -type f \( -name '*.py' -o -name '*.js' -o -name '*.html' -o -name '*.css' -o -name 'Dockerfile' \) -exec sed -i 's/\r$//' {} +
  sed -e 's/\r$//' -e 's/abysstrim-sb/guideshots-abyss/g' -e 's/10\.251\.37\./10.251.39./g' \
      -e 's#ABYSS_PUBLIC_URL=.*#ABYSS_PUBLIC_URL=http://share.example#' -e 's/127\.0\.0\.1:18343:80/127.0.0.1:18397:80/' \
      ~/sandbox/abyss-trim/compose.sandbox.yml > "$RUN/abyss/compose.sandbox.yml"
  sed 's/\r$//' ~/sandbox/abyss-trim/Caddyfile.sandbox > "$RUN/abyss/Caddyfile.sandbox"
  (cd "$RUN/abyss" && docker compose -p $AP -f compose.sandbox.yml --env-file sb.env up -d --build >/dev/null 2>&1)
  for i in $(seq 1 60); do a=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18397/healthz || true); [ "$a" = 200 ] && break; sleep 1; done
  echo "    abyss /healthz: $a (want 200)"
  echo "SANDBOX UP: Novashare doors $PJ (Jason) $PA2 (Alex); Abyss 18397. Live NOT touched."
  ;;
down)
  docker rm -f $PROXY $NAME >/dev/null 2>&1 || true
  if [ -f "$RUN/abyss/sb.env" ]; then
    (cd "$RUN/abyss" && docker compose -p $AP -f compose.sandbox.yml --env-file sb.env down -v --remove-orphans >/dev/null 2>&1) || true
  fi
  docker rmi guideshots-abyss-abyss >/dev/null 2>&1 || true
  [ -d "$RUN" ] && trash-put "$RUN"
  echo "sandbox down (containers removed, Abyss image removed, run folder in the trash)"
  ;;
*) echo "usage: shots_sbx.sh up|down"; exit 2 ;;
esac
