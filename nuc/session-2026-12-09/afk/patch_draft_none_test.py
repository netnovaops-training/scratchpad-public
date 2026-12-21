# 12-09 afk #11: tests for the "nothing changed" path of ticket_draft_badges.
import pathlib
p = pathlib.Path.home() / "nuc-homelab/bin/test_ticket_drafts.py"
s = p.read_text()
old = '        refuses(f"malformed answer refused: {why}", lambda b=bad: td.check(b), ValueError)\n'
new = old + (
    '    # 12-09: an explicit empty list = "nothing changed" (declined / duplicate), recorded and never retried\n'
    '    refuses("empty list = NothingChanged", lambda: td.check({"badges": []}), td.NothingChanged)\n'
    '    for bad in ({}, {"badges": [{"state": "meh", "kind": "data", "text": "x" * 20}]}):\n'
    '        try:\n'
    '            td.check(bad)\n'
    '        except td.NothingChanged:\n'
    '            check(f"junk is a retried failure, not NothingChanged: {bad}", False)\n'
    '        except ValueError:\n'
    '            check(f"junk is a retried failure, not NothingChanged: {str(bad)[:30]}", True)\n'
    '    td.NONE = d / "draft-none.json"   # never the real ~/ticket-stats file\n'
    '    check("missing none file = empty set", td.none_ids() == set())\n'
    '    td.NONE.write_text(\'["929"]\')\n'
    '    check("id in none file is not drafted", td.needs({"fields": {"ID": "929"}}) is False)\n'
    '    td.NONE.write_text("not json")\n'
    '    check("broken none file = empty set", td.none_ids() == set())\n')
assert s.count(old) == 1
p.write_text(s.replace(old, new))
print("patched")
