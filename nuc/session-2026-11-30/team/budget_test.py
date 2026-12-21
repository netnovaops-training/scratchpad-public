"""budget_test.py - T1139: prove LiteLLM stops a key at its budget. Temp key (budget $0.00001), 2 calls, delete key."""
import json, os, urllib.request
B = "http://127.0.0.1:4000"; MK = os.environ["LITELLM_MASTER_KEY"].strip()
def call(path, body, key):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.load(r)
    except urllib.error.HTTPError as e: return e.code, e.read()[:120].decode(errors="replace")
st, k = call("/key/generate", {"key_alias": "budget-test-tmp", "models": ["cheap-code"], "max_budget": 0.00001}, MK)
tk = k["key"]
for i in range(3):
    s, d = call("/v1/chat/completions", {"model": "cheap-code", "messages": [{"role": "user", "content": "Write 200 words about rivers."}]}, tk)
    print("call", i + 1, s, (d if isinstance(d, str) else "ok").replace(tk, "<r>")[:110])
print("delete", call("/key/delete", {"keys": [tk]}, MK)[0])
