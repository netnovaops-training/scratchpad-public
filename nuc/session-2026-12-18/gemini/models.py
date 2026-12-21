"""List Gemini models that can output images (names only; the key stays in the env, never printed)."""
import os, json, urllib.request
k = os.environ["GEMINI_API_KEY"].strip()
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": k})
try:
    d = json.load(urllib.request.urlopen(req, timeout=30))
except Exception as e:
    print("error", type(e).__name__, getattr(e, "code", "")); raise SystemExit
for m in d.get("models", []):
    n = m["name"]
    if "image" in n or "imagen" in n: print(n, m.get("supportedGenerationMethods"))
