#!/bin/sh
# gitea_mirror.sh (2026-11-29): make a Gitea pull mirror (sync every 24h) for each upstream repo in
# upstream-repos.tsv, skipping rows noted "big". Owner = Gitea org "upstream" (created if missing).
#
# Run from the PC with the token injected by Proton Pass (never in a file):
#   ssh -f -N -L 13000:127.0.0.1:3000 server@100.64.0.10
#   pass-cli run --env-file C:/Users/USER/Projects/site-export/gitea-token.env -- sh gitea_mirror.sh
#
# Needs a Gitea token with write:repository + write:organization.
# Outcome so far: 2026-11-29 the stored token ("Gitea (NUC) - PC push token") answered 401 on /api/v1/user
# (same as T0935 on 11-16), so this has NOT run yet. Re-run is safe: an existing mirror answers 409 and is skipped.
set -u
API=http://127.0.0.1:13000/api/v1
T=$(printf %s "$GITEA_TOKEN" | tr -cd '[:alnum:]')
H="Authorization: token $T"
DIR=$(dirname "$0")

code=$(curl -s -o /dev/null -w "%{http_code}" -H "$H" "$API/user")
[ "$code" = 200 ] || { echo "token check failed: HTTP $code"; exit 1; }

curl -s -o /dev/null -w "org upstream: %{http_code}\n" -H "$H" -H "Content-Type: application/json" \
  -d '{"username":"upstream","visibility":"private","description":"Pull mirrors of upstream projects in use"}' "$API/orgs"

grep -vE '^(#|repo\b)' "$DIR/upstream-repos.tsv" | while IFS="$(printf '\t')" read -r repo size note; do
  case "$note" in *big*) echo "skip (big): $repo"; continue;; esac
  name=$(printf %s "$repo" | tr '/' '_')
  body=$(printf '{"clone_addr":"https://github.com/%s.git","repo_name":"%s","repo_owner":"upstream","mirror":true,"mirror_interval":"24h","private":true,"description":"mirror of github.com/%s"}' "$repo" "$name" "$repo")
  c=$(curl -s -o /dev/null -m 1800 -w "%{http_code}" -H "$H" -H "Content-Type: application/json" -d "$body" "$API/repos/migrate")
  echo "$repo: $c"
done
