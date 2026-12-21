#!/usr/bin/env python3
"""race_test.py - prove the memory MCP loses writes without the lock proxy and keeps them all with it. T1150.

Run on the NUC: python3 race_test.py raw|proxy
raw:   4 clients each start node server-memory directly on /tmp/memrace.jsonl (the pasted guide's setup).
proxy: 4 clients each start ~/bin/memory-mcp-stdio (lockproxy) on the real file, test entity only, removed after.
Each client adds 25 observations to one shared entity. Expect 100 kept. Prints kept/expected.
OUTCOME 2026-11-30: see T1150 Review.
"""
import json
import os
import subprocess
import sys
import threading

HOME = os.path.expanduser("~")
NODE = ["/usr/bin/node", f"{HOME}/mcp-memory/node_modules/@modelcontextprotocol/server-memory/dist/index.js"]
ENT = "t1150-race"
CLIENTS, EACH = 4, 25
mode = sys.argv[1]
if mode == "raw":
    cmd, env = NODE, {**os.environ, "MEMORY_FILE_PATH": "/tmp/memrace.jsonl"}
    open("/tmp/memrace.jsonl", "w").close()
else:
    cmd, env = [f"{HOME}/bin/memory-mcp-stdio"], dict(os.environ)


def session(calls):
    """Start one client, send init + calls one by one (waiting for each reply), return the last reply."""
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                         text=True, bufsize=1)
    msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "race", "version": "1"}}}]
    last = None
    for i, (name, args) in enumerate([(None, None)] + calls):
        if i:
            msgs = [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}]
        for m in msgs:
            p.stdin.write(json.dumps(m) + "\n")
        if i == 0:
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        p.stdin.flush()
        while True:
            r = json.loads(p.stdout.readline())
            if r.get("id") == i:
                last = r
                break
    p.stdin.close()
    p.wait(timeout=20)
    return last


session([("create_entities", {"entities": [{"name": ENT, "entityType": "test", "observations": []}]})])
threads = [threading.Thread(target=session, args=([("add_observations", {"observations": [
    {"entityName": ENT, "contents": [f"c{c}-n{n}"]}]}) for n in range(EACH)],)) for c in range(CLIENTS)]
for t in threads:
    t.start()
for t in threads:
    t.join()
r = session([("open_nodes", {"names": [ENT]})])
ents = json.loads(r["result"]["content"][0]["text"])["entities"]
kept = len(ents[0]["observations"]) if ents else 0
print(f"{mode}: kept {kept}/{CLIENTS * EACH}")
session([("delete_entities", {"entityNames": [ENT]})])
if mode == "raw":
    os.remove("/tmp/memrace.jsonl")
