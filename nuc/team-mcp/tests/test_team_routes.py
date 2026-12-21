#!/usr/bin/env python3
"""test_team_routes.py - offline tests for team-mcp's gateway/private routing (P2-API-team-mcp-onto-nuc-gateway-works).

Run: python3 ~/team-mcp/test_team_routes.py [path/to/server.py]  (default ~/team-mcp/server.new.py)
Replaces urllib.request.urlopen with a recorder, so no network call is made and no key is needed.
Checks: normal delegate goes to LLM_BASE with HELPERS_KEY; a PRIVATE file or budget-looking context on a local tier
goes to LLM_PRIVATE_BASE with HELPERS_PRIVATE_KEY; a cloud tier with budget context is still refused; dropped
cloud tiers are refused as unknown.
"""
import importlib.util
import io
import json
import os
import pathlib
import sys

os.environ.update(LLM_BASE="http://gw.test", HELPERS_KEY="gwkey",
                  LLM_PRIVATE_BASE="http://pc.test", HELPERS_PRIVATE_KEY="pckey")
SERVER = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path.home() / "team-mcp" / "server.new.py")
spec = importlib.util.spec_from_file_location("srv", SERVER)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
srv.log = lambda entry: None
fails = 0
calls = []


class Resp(io.BytesIO):
    """Minimal urlopen response: JSON body + headers, usable as a context manager."""
    headers = {"x-litellm-response-cost": "0"}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=0):
    """Record (url, auth header) and return a one-message chat answer."""
    calls.append((req.full_url, req.get_header("Authorization")))
    return Resp(json.dumps({"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                            "usage": {}}).encode())


srv.urllib.request.urlopen = fake_urlopen


def check(name, cond):
    """Print one PASS/FAIL line and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


srv.delegate("hi", tier="cheap-code")
check("cloud tier -> gateway + gateway key", calls[-1] == ("http://gw.test/v1/chat/completions", "Bearer gwkey"))
srv.delegate("hi", tier="fast")
check("plain local task -> gateway", calls[-1][0].startswith("http://gw.test"))
srv.delegate("hi", tier="fast", context="my account balance is low")
check("budget context on local tier -> PC route + PC key",
      calls[-1] == ("http://pc.test/v1/chat/completions", "Bearer pckey"))
priv = srv.PRIVATE[0]
if priv.exists():
    f = next((p for p in priv.rglob("*") if p.is_file() and not srv.SECRETISH.search(str(p))), None)
    if f:
        srv.MAX_FILE_BYTES = 10       # read only a few bytes of the real file; nothing is sent anywhere
        srv.delegate("hi", tier="chat", files=[str(f)])
        check("PRIVATE file on local tier -> PC route", calls[-1][0].startswith("http://pc.test"))
try:
    srv.delegate("hi", tier="cheap-code", context="actual budget")
    check("cloud tier + budget context refused", False)
except ValueError:
    check("cloud tier + budget context refused", True)
for t in ("groq-fast", "groq-smart", "cloud-fast"):
    try:
        srv.delegate("hi", tier=t)
        check(f"dropped tier {t} refused", False)
    except ValueError:
        check(f"dropped tier {t} refused", True)
print("ALL PASS" if not fails else f"fails: {fails}")
sys.exit(1 if fails else 0)
