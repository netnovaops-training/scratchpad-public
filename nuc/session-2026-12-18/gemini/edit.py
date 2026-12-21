"""12-18 Gemini image edit: grow the tree tops that the ivy-pond photo cuts off, into a plain blue strip above.
Key from Proton Pass via pass-cli run (env GEMINI_API_KEY), never printed. Usage: [VERTEX=1] python edit.py MODEL IN OUT  (VERTEX=1: Google Cloud key, 12-18 "Gemini Cloud Council API")"""
import os, sys, json, base64, urllib.request
model, src, dst = sys.argv[1:4]
k = os.environ["GEMINI_API_KEY"].strip()
prompt = os.environ.get("PROMPT") or (
    "Edit only the region ABOVE the straight horizontal line where the photo's trees are cut off flat (about 30 percent "
    "down from the top). Everything below that line must stay exactly as it is, pixel for pixel: same trees, grass, "
    "water, framing and scale. Above the line, add only the missing upper parts of the trees that touch the line: short, "
    "rounded leafy tops 20 to 60 pixels tall, same leaf texture, colour and light. Where no tree touches the line, leave "
    "plain blue sky. No new trees, no clouds, no birds.")
body = {"contents": [{"role": "user", "parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(open(src, "rb").read()).decode()}}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": os.environ.get("ASPECT", "16:9")}}}
base = ("https://aiplatform.googleapis.com/v1/publishers/google/models/" if os.environ.get("VERTEX") else "https://generativelanguage.googleapis.com/v1beta/models/")
req = urllib.request.Request(f"{base}{model}:generateContent",
                             data=json.dumps(body).encode(), headers={"x-goog-api-key": k, "Content-Type": "application/json"})
try:
    d = json.load(urllib.request.urlopen(req, timeout=180))
except urllib.error.HTTPError as e:
    print("http", e.code, e.read().decode()[:300].replace(k, "<key>")); raise SystemExit(1)
for c in d.get("candidates", []):
    for p in c.get("content", {}).get("parts", []):
        if "inlineData" in p:
            open(dst, "wb").write(base64.b64decode(p["inlineData"]["data"])); print("saved", dst, d.get("usageMetadata", {}).get("totalTokenCount")); raise SystemExit
print("no image", json.dumps(d)[:300])
