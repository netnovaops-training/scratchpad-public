"""tier_test.py - T1139: one tiny call per helper tier with the helpers key (env HELPERS_KEY). Status/cost only."""
import json, os, sys, time, urllib.request
BASE = os.environ.get("LLM_BASE", "http://127.0.0.1:8547")
K = os.environ.get("HELPERS_KEY", "").strip()
for tier in sys.argv[1:] or ["cheap-code", "cheap-reason", "second-opinion", "coding"]:
    body = {"model": tier, "messages": [{"role": "user", "content": "Reply with the single word: ok"}], "max_tokens": 400}
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {K}", "Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.load(r)
            txt = (d["choices"][0]["message"].get("content") or "").strip()[:30]
            print(tier, r.status, f"{time.time()-t:.1f}s", "cost", r.headers.get("x-litellm-response-cost"), "|", txt)
    except Exception as e:
        print(tier, "FAIL", type(e).__name__, getattr(e, "code", ""), (e.read()[:160] if hasattr(e, "read") else b"").decode(errors="replace").replace(K, "<r>") if K else "")
