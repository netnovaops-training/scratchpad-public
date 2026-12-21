"""Drive a team-mcp server file's run_code cargo-test over JSON-RPC (stdio); print one line per case.

2026-12-08, P2-API-team-mcp-run-code-add-cargo. Usage: python3 rpc_test_cargo.py ~/team-mcp/server.new.py
Needs ~/sandbox/run-code-rust (no-dependency probe crate with a 310 MB stale target/ that must not be copied).
"""
import json
import subprocess
import sys

server = sys.argv[1]
cases = [
    ("cargo probe", {"folder": "~/sandbox/run-code-rust", "command": "cargo-test"}),
    ("cargo filter", {"folder": "~/sandbox/run-code-rust", "command": "cargo-test", "args": ["adds"]}),
    ("cargo private", {"folder": "~/money-autopilot", "command": "cargo-test"}),
    ("cargo shell", {"folder": "~/sandbox/run-code-rust", "command": "cargo-test", "args": ["x;id"]}),
    ("pytest still", {"folder": "~/sandbox/run-code-test", "command": "pytest"}),
]
reqs = [{"jsonrpc": "2.0", "id": 0, "method": "tools/list"}]
for i, (_, a) in enumerate(cases, 1):
    reqs.append({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "run_code", "arguments": a}})
p = subprocess.run([sys.executable, server], input="\n".join(json.dumps(r) for r in reqs) + "\n",
                   capture_output=True, text=True, timeout=900)
for line in p.stdout.splitlines():
    r = json.loads(line)
    if r["id"] == 0:
        rc = [t for t in r["result"]["tools"] if t["name"] == "run_code"][0]
        print("run_code enum:", rc["inputSchema"]["properties"]["command"].get("enum"))
        continue
    res = r.get("result", {})
    text = res.get("content", [{}])[0].get("text", "") if res else str(r.get("error"))
    head = text.splitlines()[0] if text else ""
    summary = [ln for ln in text.splitlines() if ln.startswith("test result") or "error" in ln.lower()][-2:]
    print(f"{cases[r['id'] - 1][0]:14} err={res.get('isError', False)} | {head[:160]} | {summary}")
if p.stderr.strip():
    print("STDERR:", p.stderr[-500:])
