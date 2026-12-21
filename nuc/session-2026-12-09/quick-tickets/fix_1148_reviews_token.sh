#!/bin/bash
# 1148 P2-SEC-reviews-gitea-token-401 (2026-12-09). Run on the NUC. Mints a read-only Gitea token for the reviews
# app (user Jason, scopes read:repository,read:user), writes it over the Pass item the .env ref points at, restarts
# the reviews container from its current image (start() of the archived reviews-deploy-nuc.sh, no rebuild), and
# tests /api/v1/user from inside the container. The token is held in a variable only: never printed or logged.
set -euo pipefail
ITEM="NUC env REVIEWS_GITEA_TOKEN (2026-12-07)"
T=$(docker exec -u git nuc-homelab-gitea-1 gitea admin user generate-access-token -u Jason \
      -t "reviews-$(date +%Y%m%d%H%M)" --scopes read:repository,read:user --raw 2>/dev/null | tail -1 | tr -cd '[:alnum:]')
[ "${#T}" -eq 40 ] || { echo "token length ${#T}, expected 40: stopped, nothing changed"; exit 1; }
"$HOME/bin/pass" item update --vault-name "NUC services" --item-title "$ITEM" --field "password=$T" >/dev/null
unset T
echo "Pass item updated"
docker rm -f reviews >/dev/null
"$HOME/bin/pass" run --env-file "$HOME/nuc-homelab/.env" -- sh -c '
    GITHUB_TOKEN="$REVIEWS_GITHUB_TOKEN" GITEA_TOKEN="$REVIEWS_GITEA_TOKEN" exec docker run -d --name reviews \
        --restart unless-stopped --network reviews-net -p 127.0.0.1:8060:8060 -v reviews_data:/data \
        -e GITHUB_TOKEN -e REVIEW_REPOS -e REVIEW_ADMINS -e GIT_BACKEND -e GITEA_TOKEN -e GITEA_REVIEW_REPOS \
        --label ai-stack.role="Reviews: pull requests and branches from Gitea or GitHub (behind SSO)" \
        reviews/server:latest >/dev/null'
docker network connect reviews-net nuc-homelab-gitea-proxy-1 2>/dev/null || true
for _ in $(seq 1 20); do curl -fsS http://127.0.0.1:8060/api/health >/dev/null 2>&1 && break; sleep 1; done
echo "health: $(curl -s -o /dev/null -w %{http_code} http://127.0.0.1:8060/api/health)"
# test with the value the container gets (same .env ref), from the host to Gitea on loopback; header via stdin, not argv
"$HOME/bin/pass" run --env-file "$HOME/nuc-homelab/.env" -- sh -c   'printf "Authorization: token %s" "$REVIEWS_GITEA_TOKEN" | curl -s -o /dev/null -w "gitea /user: %{http_code}
" -H @- http://127.0.0.1:3000/api/v1/user'
