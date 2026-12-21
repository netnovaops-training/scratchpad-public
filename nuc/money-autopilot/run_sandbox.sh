#!/bin/bash
# run_sandbox.sh - scenario tests for money_daily.mjs (P2-OPS-money-mail-stale-broadview-false-alarms, 2026-12-03).
# Runs the OLD (live copy) and NEW script against fake pull files with a stub Actual API, HOME pointed at a
# sandbox, so the live state.json, budget and mail are never touched. Prints each run's message titles.
set -u
SB="$HOME/sandbox/money-stale"
NOW=$(date +%s); OLD12=$((NOW - 12*86400)); OLD5=$((NOW - 5*86400))

acct() { # id org name age_epoch avail
  printf '{"id":"%s","org":{"name":"%s"},"name":"%s","balance":"100.00","available-balance":"%s","balance-date":%s}' "$1" "$2" "$3" "$5" "$4"
}
scenario() { # name errors_json accounts_json syncfail
  local name=$1 errs=$2 accts=$3 fail=$4
  for ver in old new; do
    local H="$SB/$name-$ver"
    mkdir -p "$H/money-autopilot" "$H/nuc-homelab/money-data/simplefin"
    cp "$SB/money_daily.$ver.mjs" "$H/money-autopilot/money_daily.mjs"
    cp "$SB/stub_lib.mjs" "$H/money-autopilot/lib.mjs"
    # 2026-12-04: money_daily.mjs imports safe_write.mjs (atomic writes); the old copy simply ignores it.
    cp "$SB/safe_write.mjs" "$H/money-autopilot/safe_write.mjs"
    ln -sfn "$HOME/money-autopilot/node_modules" "$H/money-autopilot/node_modules"
    echo '{"sent":{},"syncFails":1}' > "$H/money-autopilot/state.json"
    printf '{"errors":%s,"accounts":[%s]}' "$errs" "$accts" > "$H/nuc-homelab/money-data/simplefin/pull-20991231-000000-30d.json"
    ( cd "$H/money-autopilot" && if [ "$fail" = 1 ]; then export SYNC_FAIL_TEST=1; fi; HOME="$H" node money_daily.mjs >/dev/null 2>"$H/err.txt" ) \
      || { echo "$name $ver: CRASH"; head -3 "$H/err.txt"; continue; }
    echo "== $name $ver"
    python3 -c 'import json,sys; [print("  -", m["title"], "|", m["body"][:150]) for m in json.load(open(sys.argv[1]))["messages"]]' "$H/money-autopilot/out/messages.json"
  done
}

BV="Broadview Federal Credit Union"
# A: Broadview broken 12 days (the 12-03 situation), sync failing twice
scenario A '["Connection to '"$BV"' may need attention. Auth required"]' \
  "$(acct b1 "$BV" "Free Checking (0000)" $OLD12 21.35),$(acct b2 "$BV" "Primary Savings (0000)" $OLD12 5.00),$(acct k1 "Key Bank" "Key Smart (0000)" $NOW 900)" 1
# B: all fresh, checking low -> must match the old script
scenario B '[]' "$(acct b1 "$BV" "Free Checking (0000)" $NOW 20.00),$(acct k1 "Key Bank" "Key Smart (0000)" $NOW 900)" 0
# C: Key Bank 2 accounts stale 5 days, no errors -> one Key Bank mail
scenario C '[]' "$(acct b1 "$BV" "Free Checking (0000)" $NOW 500),$(acct k1 "Key Bank" "Saver (0000)" $OLD5 900),$(acct k2 "Key Bank" "Checking (0000)" $OLD5 50)" 0
