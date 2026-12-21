# 12-09: test for ticket_draft_badges.fallback() (empty model answer -> one 'left' badge from the Resolved note).
import pathlib
p = pathlib.Path.home() / "nuc-homelab/bin/test_ticket_drafts.py"
s = p.read_text()
old = 'print("ALL PASS" if ok else "SOME FAILED")'
new = '''    # 12-09 Jason "Use badges please": an empty answer becomes one 'left' badge from the Resolved note
    import ticket_resolved as trm
    keep = trm.get
    trm.get = lambda i, t: {"fixed": "The request was declined. Nothing else changed."}
    fb = td.fallback({"fields": {"ID": "1", "Priority / Category": "P3 \u2014 Security"}})
    check("fallback: one left badge, first sentence, kind from category",
          fb == [("left", "security", "The request was declined.")], fb)
    trm.get = lambda i, t: {"fixed": ""}
    check("fallback: no Resolved note = no badge", td.fallback({"fields": {"ID": "1"}}) == [])
    trm.get = keep
''' + old
assert s.count(old) == 1
p.write_text(s.replace(old, new))
print("patched")
