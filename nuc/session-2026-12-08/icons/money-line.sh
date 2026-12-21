#!/usr/bin/env bash
# money-line - cron wrapper for ~/learning-src/money_line.mjs (2026-12-08). Installed as ~/bin/money-line.
# Same secret sources as ~/bin/actual-mcp-stdio; values live only in this process's environment.
# Cron: */30 * * * * ~/bin/money-line >> ~/learning-src/state/money_line.log 2>&1
set -euo pipefail
export ACTUAL_SERVER_URL="http://127.0.0.1:5006"
export ACTUAL_BUDGET_SYNC_ID="655d1172-75fa-40fc-8b32-75646c4f2358"   # "My Finances"; an id, not a secret
export ACTUAL_DATA_DIR="$HOME/money-line-data"                       # own cache
ACTUAL_SESSION_TOKEN="$(tr -d '[:space:]' < "$HOME/.secrets/actual/api-session")"
ACTUAL_BUDGET_ENCRYPTION_PASSWORD="$("$HOME/bin/pass" item view --vault-name "API keys" \
  --item-title "Actual budget encryption" --field "API Key" 2>/dev/null)"
export ACTUAL_SESSION_TOKEN ACTUAL_BUDGET_ENCRYPTION_PASSWORD
exec timeout -k 10 120 node "$HOME/learning-src/money_line.mjs"
