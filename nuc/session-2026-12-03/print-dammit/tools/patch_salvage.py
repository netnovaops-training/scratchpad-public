"""patch_salvage.py (2026-12-03): the local model sometimes breaks the shape (12-03 contacts test: facts list turned
into ["Appointment Time", "2:30 PM"] strings, then the rest as top-level keys like "reschedule phone"). Salvage:
pair loose strings in facts as label/value, and turn unknown top-level string keys into facts."""
from pathlib import Path
p = Path(__file__).resolve().parent.parent / "skills.py"; s = p.read_text(encoding="utf-8")
a = '''    for f in facts[:14]:
'''
assert s.count(a) == 1
s = s.replace(a, '''    loose = [x for x in facts if isinstance(x, str)]
    facts = [x for x in facts if not isinstance(x, str)] + [
        {"label": loose[i], "value": loose[i + 1]} for i in range(0, len(loose) - 1, 2)]
    known = {"kind", "title", "subtitle", "facts", "sections", "table", "total", "todo", "callout"}
    facts += [{"label": k.title(), "value": v} for k, v in d.items() if k not in known and isinstance(v, str)]
    for f in facts[:14]:
''')
p.write_text(s, encoding="utf-8", newline="\n"); print("patched")
