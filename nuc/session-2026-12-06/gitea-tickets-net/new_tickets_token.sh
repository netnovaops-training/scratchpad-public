#!/usr/bin/env bash
# new_tickets_token.sh - give the Tickets container a fresh Gitea token (P2-OPS-tickets-app-cannot-reach-gitea-gitea).
# Why: the old GITEA_TOKEN in ~/nuc-homelab/tickets.env gets 401 on every API path (12-06), and its value was printed
# once in a PC session log, so it is burned either way. Run ON the NUC (Jason runs it; the auto-mode classifier
# refuses to let Claude mint a credential). Prints lengths and HTTP status lines only, never the token.
set -euo pipefail
ENV="$HOME/nuc-homelab/tickets.env"
cp -p "$ENV" "$HOME/archive/2026-12-06/tickets.env.before-gitea-token"
chmod 600 "$HOME/archive/2026-12-06/tickets.env.before-gitea-token"
NAME="tickets-$(date +%Y%m%d-%H%M)"
T=$(docker exec -u git nuc-homelab-gitea-1 gitea admin user generate-access-token \
      --username Jason --token-name "$NAME" --scopes "write:repository,read:user" --raw 2>/dev/null | tr -cd '[:alnum:]')
echo "new token $NAME, length ${#T}"
[ "${#T}" -eq 40 ] || { echo "unexpected length: tickets.env NOT changed"; exit 1; }
printf %s "$T" | python3 -c '
import pathlib, re, sys
t = sys.stdin.read(); p = pathlib.Path.home() / "nuc-homelab/tickets.env"; s = p.read_text()
s2, n = re.subn(r"(?m)^GITEA_TOKEN=.*$", lambda m: "GITEA_TOKEN=" + t, s)
assert n == 1, "GITEA_TOKEN line not found"
p.write_text(s2); print("tickets.env updated (mode stays 600)")'
unset T
# Recreate the container with the same settings as deploy-nuc.sh start() so it re-reads tickets.env.
docker rm -f tickets >/dev/null
docker run -d --name tickets --restart unless-stopped --network tickets-net -p 127.0.0.1:8050:8050 \
  -v tickets_data:/data --env-file "$ENV" \
  --label ai-stack.role="Tickets: ticket editor, posts to the Toolbox logbook (behind SSO)" tickets/server:latest >/dev/null
docker network connect tickets-net languagetool 2>/dev/null || true
sleep 3
docker exec tickets bash -c 'exec 3<>/dev/tcp/nuc-homelab-gitea-proxy-1/80
printf "GET /api/v1/user/repos?limit=1 HTTP/1.0\r\nHost: x\r\nAuthorization: token %s\r\n\r\n" "$GITEA_TOKEN" >&3
echo "tickets -> gitea: $(head -1 <&3)"'
curl -fsS -o /dev/null -w "tickets health %{http_code}\n" http://127.0.0.1:8050/api/health
