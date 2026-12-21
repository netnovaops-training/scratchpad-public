#!/bin/bash
# Rotate Homebox's API-key pepper (2026-12-09, ticket P2-SEC-rotate-homebox-api-key-pepper-printed: the old value was
# printed in a Claude transcript). Checked first: api_keys table has 0 rows and the receipts bot signs in with a
# password, so nothing depends on the old pepper. New value: 48 random bytes, base64 (64 chars), written over the Pass
# item the .env ref points at; held in a variable only, never printed. Then Homebox is recreated via ~/bin/dc.
set -euo pipefail
V=$(openssl rand -base64 48 | tr -d '\n')
[ "${#V}" -eq 64 ] || { echo "bad length ${#V}: stopped"; exit 1; }
"$HOME/bin/pass" item update --vault-name "NUC services" --item-title "NUC env HBOX_AUTH_API_KEY_PEPPER (2026-12-07)" \
  --field "password=$V" >/dev/null
NEWFP=$(printf %s "$V" | sha256sum | cut -c1-8); unset V
echo "Pass item updated"
"$HOME/bin/dc" up -d --no-deps --force-recreate homebox 2>&1 | tail -1
sleep 8
RUNFP=$(docker inspect homebox --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^HBOX_AUTH_API_KEY_PEPPER=//p' | tr -d '\n' | sha256sum | cut -c1-8)
[ "$NEWFP" = "$RUNFP" ] && echo "running container has the new pepper (fingerprints match)" || echo "MISMATCH: container did not pick up the new pepper"
echo "state: $(docker inspect homebox --format '{{.State.Status}}'), status API: $(curl -s -o /dev/null -w %{http_code} http://127.0.0.1:8090/api/v1/status)"
