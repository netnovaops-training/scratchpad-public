"""12-21 commit-review follow-up: keep every unsent email when trimming mailq.json; strip control characters from
the paper name before it becomes an email subject. Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
p = Path("mailq.py"); s = p.read_text()
pairs = [('    tmp.write_text(json.dumps(q[-200:]))',
          '    sent = [x for x in q if x.get("sent")]   # 12-21: trim only sent ones; unsent always stay\n'
          '    tmp.write_text(json.dumps(sent[-150:] + [x for x in q if not x.get("sent")]))'),
         ('    if not to or to.endswith(".local"):\n        return',
          '    if not to or to.endswith(".local"):\n        return\n'
          '    name = "".join(ch for ch in str(name) if ch.isprintable())[:120]   # 12-21: subject-safe')]
for a, b in pairs:
    if b in s: continue
    assert a in s, a[:50]; s = s.replace(a, b, 1)
p.write_text(s); print("patched")
