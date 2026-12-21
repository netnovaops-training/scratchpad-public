#!/usr/bin/env python3
"""test_budget_summary.py - tests for team-mcp budget_summary (2026-12-06, P2-API-team-mcp-budget-summary-read-local).

Run: python3 ~/team-mcp/test_budget_summary.py [path/to/server.py] [--live]
     (default ~/team-mcp/server.new.py)
Offline checks (always): every cloud tier is refused BEFORE the budget script runs (subprocess.run is replaced by
a trap that fails the test if called), unknown tier refused, bad month refused, script failure shows only its own
"Error:" line, the tagged JSON line is the one sent to the model, and the model call gets the local tier.
--live: one real call with tier "fast" (needs HELPERS_KEY in the environment, start via ~/bin/pass run or the
wrapper); prints only PASS/FAIL and the answer length, never the budget numbers.
"""
import importlib.util
import pathlib
import subprocess
import sys

args = [a for a in sys.argv[1:] if a != "--live"]
LIVE = "--live" in sys.argv
SERVER = pathlib.Path(args[0] if args else pathlib.Path.home() / "team-mcp" / "server.new.py")
fails = 0


def check(name, cond):
    """Print one PASS/FAIL line and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


def raises(fn, exc, text=""):
    """True when fn() raises exc whose message contains text."""
    try:
        fn()
    except exc as e:
        return text in str(e)
    return False


spec = importlib.util.spec_from_file_location("srv", SERVER)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)
srv.log = lambda entry: None          # tests never write ~/team-mcp/calls.jsonl

real_run, real_llm = srv.subprocess.run, srv.llm
ran = []


def trap(*a, **k):
    """Stand-in for subprocess.run that records the call; a refused tier must never reach it."""
    ran.append(a)
    raise AssertionError("budget script ran")


class Done:
    """Minimal CompletedProcess stand-in."""
    def __init__(self, code, out, err=""):
        self.returncode, self.stdout, self.stderr = code, out, err


srv.subprocess.run = trap
for tier in sorted(srv.CLOUD):
    check(f"cloud tier {tier} refused", raises(lambda: srv.budget_summary(tier=tier), ValueError, "local tiers only"))
check("unknown tier refused", raises(lambda: srv.budget_summary(tier="gpt-x"), ValueError, "local tiers only"))
check("bad month refused", raises(lambda: srv.budget_summary(month="2026-13"), ValueError, "YYYY-MM"))
check("month with shell text refused", raises(lambda: srv.budget_summary(month="2026-12;id"), ValueError, "YYYY-MM"))
check("long question refused", raises(lambda: srv.budget_summary(question="x" * 1001), ValueError, "shorten"))
check("budget script never ran for refused calls", ran == [])
cmds = []
srv.subprocess.run = lambda cmd, **k: (cmds.append((cmd, k)), Done(0, "BUDGET_SUMMARY_JSON {\"month\":\"2026-12\"}"))[1]
srv.llm = lambda *a, **k: ("ok", {}, None)
srv.budget_summary(month="2026-12")
c, kw = cmds[0]
check("node runs under coreutils timeout inside flock (audit fix)",
      c[:4] == ["flock", "-w", "60", str(srv.BUDGET_DIR / ".lock")] and c[4:8] == ["timeout", "-k", "5", "100"]
      and c[8:] == ["node", "budget_summary.mjs", "2026-12"])
check("python backstop longer than lock wait + node + grace", kw.get("timeout", 0) > 60 + 100 + 5)
srv.llm = real_llm


srv.subprocess.run = lambda *a, **k: Done(2, "", "some /home/x path noise\nError: month must be YYYY-MM\n")
check("script error shows only its Error line",
      raises(lambda: srv.budget_summary(month="2026-12"), RuntimeError, "Error: month must be YYYY-MM"))
srv.subprocess.run = lambda *a, **k: Done(0, "[Breadcrumb] noise\n")
check("missing tagged line is an error", raises(lambda: srv.budget_summary(), RuntimeError, "budget read failed"))

seen = {}


def fake_llm(tier, messages, max_tokens, private=False):
    """Record what would go to the model (and whether it took the private, no-cloud-fallback route)."""
    seen["tier"], seen["user"], seen["private"] = tier, messages[-1]["content"], private
    return "summary text", {"prompt_tokens": 1, "completion_tokens": 1}, None


srv.subprocess.run = lambda *a, **k: Done(0, 'noise\nBUDGET_SUMMARY_JSON {"month": "2026-12", "groups": []}\nmore\n')
srv.llm = fake_llm
out = srv.budget_summary(month="2026-12", tier="chat", question="overspent?")
check("local tier used", seen.get("tier") == "chat")
# 2026-12-08 (P2-API-team-mcp-onto-nuc-gateway-works): budget numbers must take the PC route, never the gateway,
# whose local tiers fall back to cloud when the PC is off.
check("budget call uses the private route", seen.get("private") is True)
check("tagged JSON sent, noise not", '"groups": []' in seen.get("user", "") and "noise" not in seen.get("user", ""))
check("question passed", "overspent?" in seen.get("user", ""))
check("result labelled as data", out.startswith("[budget summary for 2026-12 by local tier chat; DATA"))
check("raw numbers not in result", '"groups"' not in out)

if LIVE:
    srv.subprocess.run, srv.llm = real_run, real_llm
    try:
        live = srv.budget_summary(tier="fast")
        body = live.split("\n\n", 1)[-1]
        check(f"live call with tier fast answered ({len(body)} chars)", live.startswith("[budget summary") and
              len(body.strip()) > 20)
    except Exception as e:  # noqa: BLE001 - report, do not print data
        check(f"live call failed: {type(e).__name__}: {str(e)[:160]}", False)

print(f"{'ALL PASS' if not fails else str(fails) + ' FAIL'}")
sys.exit(1 if fails else 0)
