"""Drive server.new.py run_code over JSON-RPC (stdio) with several cases; print one line per case."""
import json
import subprocess
import sys

server = sys.argv[1]
cases = [
    ("probe pytest", {"folder": "~/sandbox/run-code-test", "command": "pytest"}),
    ("ruff", {"folder": "~/sandbox/run-code-test", "command": "ruff"}),
    ("timeout 15s", {"folder": "~/sandbox/run-code-test", "command": "pytest", "args": ["slow_probe.py"],
                     "timeout": 15}),
    ("outside roots", {"folder": "/etc", "command": "pytest"}),
    ("private", {"folder": "~/money-autopilot", "command": "pytest"}),
    ("bad command", {"folder": "~/sandbox/run-code-test", "command": "bash"}),
    ("bad arg", {"folder": "~/sandbox/run-code-test", "command": "pytest", "args": ["../../etc"]}),
    ("shell arg", {"folder": "~/sandbox/run-code-test", "command": "pytest", "args": ["x;id"]}),
]
reqs = [{"jsonrpc": "2.0", "id": 0, "method": "tools/list"}]
for i, (_, a) in enumerate(cases, 1):
    reqs.append({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": "run_code", "arguments": a}})
p = subprocess.run([sys.executable, server], input="\n".join(json.dumps(r) for r in reqs) + "\n",
                   capture_output=True, text=True, timeout=300)
for line in p.stdout.splitlines():
    r = json.loads(line)
    if r["id"] == 0:
        print("tools:", [t["name"] for t in r["result"]["tools"]])
        continue
    res = r.get("result", {})
    text = res.get("content", [{}])[0].get("text", "") if res else str(r.get("error"))
    head = text.splitlines()[0] if text else ""
    tail = [ln for ln in text.splitlines() if ln.strip()][-1:] if text else []
    print(f"{cases[r['id'] - 1][0]:14} err={res.get('isError', False)} | {head[:150]} | {tail}")
if p.stderr.strip():
    print("STDERR:", p.stderr[-500:])
