#!/usr/bin/env python3
"""gw_test.py [tiers...] - T1156: one tiny call per gateway tier; prints tier, HTTP status, model that answered, cost.
Key from env GW_TEST_KEY (Pass-injected); base from GW_BASE (default http://127.0.0.1:4100). Never prints the key or
the reply text beyond 40 chars. "image" tiers make ONE real image (about $0.04) and print only its byte size.
OUTCOME: results go in T1156 Review in TODO-ALL.md.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("GW_BASE", "http://127.0.0.1:4100")
KEY = os.environ["GW_TEST_KEY"].strip()
H = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}


def post(path, body, timeout=180):
    """POST JSON; returns (status, parsed body or error text, response headers)."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=H)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.load(r), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:200], dict(e.headers)
    except Exception as e:  # timeouts, refused: report the class only
        return 0, type(e).__name__, {}


for tier in sys.argv[1:]:
    t0 = time.time()
    if tier.startswith("image"):
        st, body, hd = post("/v1/images/generations", {"model": tier, "prompt": "a small green leaf icon, flat, white "
                                                       "background", "n": 1, "size": "1024x1024"})
        info = ""
        if st == 200:
            d = body["data"][0]
            raw = base64.b64decode(d["b64_json"]) if d.get("b64_json") else b""
            info = f"bytes={len(raw)} url={'yes' if d.get('url') else 'no'}"
        else:
            info = str(body)[:160]
    else:
        st, body, hd = post("/v1/chat/completions", {"model": tier, "max_tokens": 400, "messages": [
            {"role": "user", "content": "Reply with the single word: ok"}]})
        info = (f"model={body.get('model')} reply={((body['choices'][0]['message'].get('content') or '')[:40])!r}"
                if st == 200 else str(body)[:160])
    print(f"{tier}: {st} {time.time() - t0:.1f}s cost={hd.get('x-litellm-response-cost', '?')} {info}")
