#!/usr/bin/env bash
# test_homelab_mcp.sh - pipes JSON-RPC into homelab_mcp.py and checks the answers.
# Part 1 (read-only, LIVE list): the md5 of every ticket file must be the same after.
# Part 2 (--write, SANDBOX copy under TICKETS_REPO in /tmp): new, note, status, close, bad inputs.
# Rewritten 2026-12-06 (P2-API-missing-mcp-server-list) for the ticket system; the 11-21 version tested the retired
# TODO-ALL.md tools. Usage: bash test_homelab_mcp.sh [path/to/homelab_mcp.py]
set -u
PY=${1:-$HOME/learning-src/homelab_mcp.py}
fails=0
sum_tickets() { find "$1/tickets" -name '*.md' -type f -print0 | sort -z | xargs -0 md5sum | md5sum | cut -d' ' -f1; }
run() { python3 "$PY" "$@"; }
chk() { if python3 -c "import json,sys;r={};[r.__setitem__(m.get('id'),m) for m in map(json.loads,sys.stdin.read().splitlines())];t=lambda i:r[i]['result']['content'][0]['text'];sys.exit(0 if ($2) else 1)" <<<"$OUT"; then echo "PASS $1"; else echo "FAIL $1"; fails=$((fails+1)); fi; }

# ---- part 1: read-only on the live list
B=$(sum_tickets ~/nuc-homelab)
NEXT=$(~/nuc-homelab/bin/tickets.py next --skip ~/nuc-homelab/autopilot-skip.txt --json | python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])')
OUT=$(printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' \
 '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"ticket_next","arguments":{"limit":3}}}' \
 '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"ticket_find","arguments":{"query":"mcp server"}}}' \
 '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"ticket_show","arguments":{"name":"P2-NET-mcp-server-homelab-over-ssh-stdlib"}}}' \
 '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"ticket_show","arguments":{"name":"../../etc/passwd"}}}' \
 '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"ticket_close","arguments":{"name":"x","evidence":"y"}}}' \
 '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"ticket_next","arguments":{"limit":"x"}}}' \
 '{"jsonrpc":"2.0","id":9,"method":"tools/call","params":{"name":"ticket_questions","arguments":{}}}' \
 '{"jsonrpc":"2.0","id":10,"method":"nope"}' \
 'not json' \
 | run)
chk "initialize -> serverInfo homelab 0.2" "r[1]['result']['serverInfo']=={'name':'homelab','version':'0.2'}"
chk "notification gets no reply (11 replies)" "len(r)==11"
chk "tools/list read-only set" "{x['name'] for x in r[2]['result']['tools']}=={'ticket_find','ticket_next','ticket_show','ticket_questions','services','backup_status'}"
chk "ticket_next first line = tickets.py next --skip ($NEXT)" "t(3).split()[0]=='$NEXT' and len(t(3).splitlines())==3"
chk "ticket_find 'mcp server' finds this ticket" "'P2-API-missing-mcp-server-list' in t(4)"
chk "ticket_show returns file + code notes" "t(5).startswith('# P2-NET-mcp-server-homelab-over-ssh-stdlib') and 'code notes (todo-code)' in t(5)"
chk "ticket_show path trick refused" "r[6]['result']['isError'] and 'not a ticket name' in t(6)"
chk "write tool refused without --write" "r[7]['error']['code']==-32602"
chk "bad limit -> plain message" "'whole number' in t(8)"
chk "ticket_questions lists Q lines" "'  Q: ' in t(9)"
chk "unknown method -32601" "r[10]['error']['code']==-32601"
chk "bad JSON -32700" "r[None]['error']['code']==-32700"
A=$(sum_tickets ~/nuc-homelab)
[ "$A" = "$B" ] && echo "PASS live tickets unchanged" || { echo "FAIL live tickets changed"; fails=$((fails+1)); }

# ---- part 2: --write on a sandbox copy
SB=$(mktemp -d /tmp/hmcp-sb.XXXX)
cp -a ~/nuc-homelab/tickets ~/nuc-homelab/autopilot-skip.txt "$SB/"
mkdir -p "$SB/todo-code"
OUT=$(printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"ticket_new","arguments":{"pri":"P3","cat":"DOC","title":"MCP sandbox test ticket"}}}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"ticket_note","arguments":{"name":"P3-DOC-mcp-sandbox-test-ticket","text":"note from test"}}}' \
 '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"ticket_status","arguments":{"name":"P3-DOC-mcp-sandbox-test-ticket","status":"Verified"}}}' \
 '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"ticket_status","arguments":{"name":"P3-DOC-mcp-sandbox-test-ticket","status":"Next"}}}' \
 '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"ticket_close","arguments":{"name":"P3-DOC-mcp-sandbox-test-ticket","evidence":"  "}}}' \
 '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"ticket_close","arguments":{"name":"P3-DOC-mcp-sandbox-test-ticket","evidence":"sandbox test"}}}' \
 '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"ticket_new","arguments":{"pri":"P9","cat":"DOC","title":"bad"}}}' \
 | TICKETS_REPO="$SB" run --write)
chk "write tools listed with --write" "{'ticket_new','ticket_note','ticket_status','ticket_close'}<={x['name'] for x in r[1]['result']['tools']}"
chk "ticket_new created" "t(2)=='Created P3-DOC-mcp-sandbox-test-ticket'"
chk "ticket_note OK" "t(3)=='OK'"
chk "status Verified refused" "r[4]['result']['isError']"
chk "status Next OK" "t(5)=='OK'"
chk "close with blank evidence refused" "r[6]['result']['isError'] and 'evidence' in t(6)"
chk "close with evidence OK" "t(7)=='Closed'"
chk "bad priority refused" "r[8]['result']['isError']"
F="$SB/tickets/closed/P3-DOC-mcp-sandbox-test-ticket.md"
if [ -f "$F" ] && grep -q 'note from test' "$F" && grep -q 'Status:\*\* Verified' "$F" && grep -q 'mcp-sandbox-test-ticket' "$SB/DONE-LOG.md" \
   && grep -q 'P3-DOC-mcp-sandbox-test-ticket' "$SB/TODO.md"; then echo "PASS sandbox file, DONE-LOG and index updated"; else echo "FAIL sandbox files"; fails=$((fails+1)); fi
[ "$(sum_tickets ~/nuc-homelab)" = "$B" ] && echo "PASS live tickets still unchanged" || { echo "FAIL live changed by sandbox run"; fails=$((fails+1)); }
echo "sandbox: $SB (left for a look; /tmp is cleared at reboot)"
echo "$fails failed"
exit $((fails>0))
