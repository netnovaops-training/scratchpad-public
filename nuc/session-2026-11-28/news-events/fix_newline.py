"""fix_newline.py - one-off (2026-11-28): patch_split_mail.py's "\\n" arrived as a real line break inside a
string in capital_events.py (shell quoting). Replace that broken call with chr(10).join, no backslashes."""
from pathlib import Path

p = Path.home() / "learning-src/capital_events.py"
s = p.read_text(encoding="utf-8")
bad = 'msg.set_content("' + chr(10) + '".join(lines))'
assert s.count(bad) == 1, s.count(bad)
p.write_text(s.replace(bad, "msg.set_content(chr(10).join(lines))"), encoding="utf-8")
print("fixed")
