"""Gateway key 'sparkyfitness': $3/day (Jason 12-17: "claudes limit could go up") and its model list
(+ groq, groq-fast). Prints only the new cap and models. Run with tunnel 14100 + gw-master.refs."""
import json
import os
import urllib.request

H = {"Authorization": f"Bearer {os.environ['GW_MASTER_KEY'].strip()}", "Content-Type": "application/json"}
MODELS = ["fast", "chat", "vision", "claude", "claude-vision", "cloud-vision", "groq", "groq-fast", "gemini-free", "gemini-search"]


def call(path, body=None):
    """GET or POST one gateway admin path with the master key."""
    req = urllib.request.Request("http://127.0.0.1:14100" + path,
                                 data=json.dumps(body).encode() if body is not None else None, headers=H)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


k = call("/key/list?key_alias=sparkyfitness&return_full_object=true")["keys"][0]
tok = k.get("token") or k.get("key")
res = call("/key/update", {"key": tok, "max_budget": 3.0, "rpm_limit": 60, "models": MODELS})
print("sparkyfitness cap", res.get("max_budget"), "models", res.get("models"))
