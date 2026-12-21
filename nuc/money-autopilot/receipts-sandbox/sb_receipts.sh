#!/bin/bash
# sb_receipts.sh - sandbox test for P2-BAK-receipt-matcher-saves-memory-very-end (2026-12-10 autopilot).
# Runs OLD (live copy) and NEW receipts.mjs with HOME=sandbox, a fake Paperless on 127.0.0.1:18731 and a stub
# Actual (receipts_stub_lib.mjs). Never touches the live budget, Paperless, Pass or ~/money-autopilot state.
set -u
SB="$HOME/sandbox/receipts-persist"; LIVE="$HOME/money-autopilot"
PORT=18731
python3 "$SB/fake_paperless.py" $PORT & FP=$!
trap 'kill $FP 2>/dev/null' EXIT
sleep 1

run() { # name version kill_at existing_note
  local name=$1 ver=$2 kill=$3 note=$4 H="$SB/run-$1-$2"
  mkdir -p "$H/money-autopilot/out"
  cp "$SB/receipts.$ver.mjs" "$H/money-autopilot/receipts.mjs"
  cp "$SB/receipts_stub_lib.mjs" "$H/money-autopilot/lib.mjs"
  cp "$LIVE/safe_write.mjs" "$H/money-autopilot/safe_write.mjs"
  cp "$SB/fake_paperless_load.py" "$H/paperless_load.py"
  ln -sfn "$LIVE/node_modules" "$H/money-autopilot/node_modules"
  echo '{"lastId":100,"receipts":{}}' > "$H/money-autopilot/receipts-state.json"
  rm -f "$H/money-autopilot/out/receipt-messages.json" "$H/notes.log"
  ( cd "$H/money-autopilot" && HOME="$H" RECEIPTS_PL_URL="http://127.0.0.1:$PORT" STUB_KILL_AT="$kill" STUB_NOTE="$note" \
      STUB_LOG="$H/notes.log" timeout 60 node receipts.mjs --apply >"$H/out.txt" 2>&1 ); local rc=$?
  echo "== $name $ver exit=$rc"
  python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); print("  lastId", s["lastId"], "receipts", {k:v.get("status") for k,v in s["receipts"].items()})' "$H/money-autopilot/receipts-state.json"
  echo "  notes written: $(cat "$H/notes.log" 2>/dev/null | tr '\n' ' ')"
}
# K: killed (like timeout 300) while writing the 2nd note. Docs 101,102 receipts; 103 not a receipt.
run K oldsb 2 ""; run K new 2 ""
# A: all fine
run A oldsb 0 ""; run A new 0 ""
# G: state was lost, charge t101 already carries "Receipt #101" -> must NOT note a second charge
run G oldsb 0 "t101:101"; run G new 0 "t101:101"
# N: decoy: t101 notes say Receipt #1012 (another receipt) -> must still match 101 normally, not mark it
run N new 0 "t101b:1012"
# R: rerun NEW after K new was killed (state kept): doc 102 note exists on t102 but state lost -> guard marks matched
H="$SB/run-K-new"; rm -f "$H/notes.log"
( cd "$H/money-autopilot" && HOME="$H" RECEIPTS_PL_URL="http://127.0.0.1:$PORT" STUB_KILL_AT=0 STUB_NOTE="t102:102" STUB_LOG="$H/notes.log" timeout 60 node receipts.mjs --apply >"$H/out2.txt" 2>&1 ); echo "== R rerun after kill exit=$?"
python3 -c "import json,sys; s=json.load(open(sys.argv[1])); print(\"  lastId\", s[\"lastId\"], {k:v.get(\"status\") for k,v in s[\"receipts\"].items()})" "$H/money-autopilot/receipts-state.json"
echo "  notes written: $(cat "$H/notes.log" 2>/dev/null | tr "\n" " ")"; grep -h "already noted\|MATCH" "$H/out2.txt"
