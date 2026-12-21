#!/usr/bin/env bash
# fix_budget_key_field.sh - 2026-12-02: the budget scripts could not open the budget since 2026-12-01.
#
# Jason: "We need to connect budget back to the new domain and secure it."
# FOUND: money-autopilot (daily.log from 12-01: "Error: Field does not exist: password"), the Claude Code
#   actual-budget MCP (silent exit: `set -e` + the failed Pass read) and actual-run all read
#   Proton Pass "API keys" / "Actual budget encryption" --field password. That item is a custom item whose
#   secret field is named "API Key" (checked on NUC pass-cli 2.6.0 and PC 2.4.2: "password" fails on both).
# PROVED before this change: a one-off script reading --field "API Key" opened "My Finances" (16 accounts).
# CHANGE: the three readers ask for "API Key"; backups to ~/archive/2026-12-02/budget/ first.
#   The MCP's own cache ~/actual-mcp-data looped "out-of-sync" (stale since 11-17, local messages from 11-15/16
#   that the server no longer accepts); it goes to the 30-day trash and is rebuilt from the server on next start.
# Run on the NUC. Literal paths only.
set -euo pipefail
B=/home/user/archive/2026-12-02/budget
mkdir -p "$B"
cp -p /home/user/money-autopilot/lib.mjs /home/user/bin/actual-mcp-stdio /home/user/bin/actual-run "$B/"
sed -i 's/"--field", "password"\]/"--field", "API Key"]/; s#(Login, password field)#(field "API Key"; was "password" until 2026-12-02)#' \
  /home/user/money-autopilot/lib.mjs
sed -i 's/--field password 2>/--field "API Key" 2>/; s/"Actual budget encryption", field password,/"Actual budget encryption", field "API Key",/' \
  /home/user/bin/actual-mcp-stdio /home/user/bin/actual-run
grep -c '"API Key"' /home/user/money-autopilot/lib.mjs /home/user/bin/actual-mcp-stdio /home/user/bin/actual-run
node --check /home/user/money-autopilot/lib.mjs && bash -n /home/user/bin/actual-mcp-stdio && bash -n /home/user/bin/actual-run
trash-put /home/user/actual-mcp-data
echo done
