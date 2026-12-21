#!/usr/bin/env python3
"""gw_fallback_test.py - T1156: prove "PC off" behaviour without turning the PC off. LiteLLM's mock_testing_fallbacks
makes the first deployment fail on purpose: normal tiers must answer from cloud, private tiers must FAIL.
Key from env GW_TEST_KEY. Prints tier, status, model that answered. OUTCOME: T1156 Review."""
import json, os, urllib.error, urllib.request
H = {"Authorization": "Bearer " + os.environ["GW_TEST_KEY"].strip(), "Content-Type": "application/json"}
for tier in ["chat", "fast", "reasoning", "private", "private-long"]:
    body = {"model": tier, "max_tokens": 300, "mock_testing_fallbacks": True,
            "messages": [{"role": "user", "content": "Reply with the single word: ok"}]}
    req = urllib.request.Request("http://127.0.0.1:4100/v1/chat/completions", data=json.dumps(body).encode(), headers=H)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            print(tier, r.status, "answered by", json.load(r).get("model"), "| fallback hdr", r.headers.get("x-litellm-attempted-fallbacks"))
    except urllib.error.HTTPError as e:
        print(tier, e.code, "FAILED (no fallback)" if "private" in tier else "FAILED", e.read()[:90])
