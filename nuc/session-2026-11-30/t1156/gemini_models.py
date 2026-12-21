#!/usr/bin/env python3
"""gemini_models.py - list the Gemini models this key can use that make images (T1156, 2026-12-01).
Key from env GEMINI_API_KEY, sent as the x-goog-api-key header (never in a URL); only model names are printed."""
import json, os, urllib.request
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                             headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
data = json.load(urllib.request.urlopen(req, timeout=20))
for m in data.get("models", []):
    n = m["name"]
    if "image" in n or "imagen" in n or "predict" in m.get("supportedGenerationMethods", []):
        print(n, m.get("supportedGenerationMethods"))
