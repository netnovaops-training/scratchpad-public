"""Check a Google Cloud (Vertex AI express) key with a tiny text call; prints status and error text only, key blanked."""
import os, json, urllib.request, urllib.error
k = os.environ["GEMINI_API_KEY"].strip()
for model in ("gemini-2.5-flash", "gemini-2.5-flash-image"):
    url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": "Say ok"}]}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"x-goog-api-key": k, "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=60)); print(model, "OK", list(d)[:3])
    except urllib.error.HTTPError as e:
        print(model, e.code, e.read().decode()[:300].replace(k, "<key>"))
