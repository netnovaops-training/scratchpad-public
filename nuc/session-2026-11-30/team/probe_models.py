"""probe_models.py - list model ids for DeepSeek and OpenAI keys (from env). Prints status + ids only, never keys."""
import json, os, urllib.request
for name, url, var in (("deepseek", "https://api.deepseek.com/models", "DEEPSEEK_API_KEY"),
                       ("openai", "https://api.openai.com/v1/models", "OPENAI_API_KEY")):
    k = os.environ.get(var, "").strip()
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {k}", "User-Agent": "homelab-probe"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ids = sorted(m["id"] for m in json.load(r)["data"])
            print(name, r.status, len(ids), [i for i in ids if any(w in i for w in ("deepseek", "gpt-5", "gpt-4.1", "o4", "mini"))][:15])
    except Exception as e:
        print(name, "FAIL", type(e).__name__, getattr(e, "code", ""))
