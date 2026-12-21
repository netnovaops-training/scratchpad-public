"""One real ticket_write call through the same path Claude Code uses: ssh -T ... ~/bin/team-mcp-stdio."""
import json, subprocess
msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ticket_write", "arguments": {
            "action": "note", "name": "P2-API-ticket-mcp-write-tools-usable-away",
            "text": "Real request check 2026-12-09: this line was written through the team MCP ticket_write tool over ssh stdio."}}}]
p = subprocess.run(["ssh", "-T", "-o", "ConnectTimeout=10", "server@100.64.0.10", "/home/user/bin/team-mcp-stdio"],
                   input="".join(json.dumps(m) + "\n" for m in msgs), capture_output=True, text=True, timeout=90)
for line in p.stdout.splitlines():
    r = json.loads(line)
    if r.get("id") == 2:
        print("tools:", [t["name"] for t in r["result"]["tools"]])
    if r.get("id") == 3:
        print("call:", r["result"]["content"][0]["text"][:300], "isError:", r["result"].get("isError", False))
