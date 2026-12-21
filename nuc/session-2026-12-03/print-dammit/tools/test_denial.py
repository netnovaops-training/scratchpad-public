"""Fake-router test of the recall-denial nudge (no model)."""
import sys, types
sys.path.insert(0, "/app")
from app import server
def mk(content, calls=None):
    m = types.SimpleNamespace(content=content, tool_calls=calls or [])
    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=m)])
call = types.SimpleNamespace(id="c1", function=types.SimpleNamespace(name="recall", arguments='{"query":"cpap"}'))
for label, replies, want in [
    ("nudge works", [mk("", [call]), mk("I don't have access to your documents."), mk("You have the CPAP Machine Fact Sheet from 2026-11-04.")], "CPAP Machine Fact Sheet."),
    ("still refuses -> notes", [mk("", [call]), mk("I don't have access."), mk("Sorry, I cannot access that.")], "## "),
    ("normal answer untouched", [mk("", [call]), mk("Your CPAP sheet (2026-11-04) says clean the mask.")], "Your CPAP sheet"),
]:
    ag = server._agent_for("user5@example.com", "Mom", "test")
    it = iter(replies)
    ag.router = types.SimpleNamespace(chat=lambda *a, **k: next(it), embed=ag.router.embed)
    ag._tool_schema = lambda q: []
    out = ag.send("what papers do I have about my CPAP?")
    print("PASS" if out.startswith(want) or want in out[:60] else "FAIL", label, "|", out[:70].replace("\n", " "))
