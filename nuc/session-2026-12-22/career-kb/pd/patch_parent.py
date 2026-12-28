#!/usr/bin/env python3
"""patch_parent.py (12-22, security review of patch_code.py): a Chrome linked from a phone belongs to that phone. Switching the phone off switches its Chrome off too;
one live Chrome per phone; a linked Chrome can't link others. Run after patch_code.py in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = [('def new(name, who):\n    tok = secrets.token_urlsafe(32)\n    with LOCK:\n        rows = _load()\n', '''def new(name, who, parent=""):
    """A new device link. With a parent (the phone it was linked from), it replaces that phone's earlier one."""
    tok = secrets.token_urlsafe(32)
    with LOCK:
        rows = _load()
        if parent and not any(r["id"] == parent and not r.get("off") for r in rows):   # switched off a moment ago
            return ""
        for r in rows:
            if parent and r.get("parent") == parent and not r.get("off"):
                r["off"] = int(time.time())
'''),
 ('"made": int(time.time()), "seen": 0})', '"made": int(time.time()), "seen": 0, **({"parent": parent} if parent else {})})'),
 ('", Chrome", who).rsplit("/", 1)[1]', '", Chrome", who, maker["id"]).rpartition("/")[2]'),
 ('    if not row:\n        h.send(403, {"error": "Open Print Dammit from your home screen first."})', '    if not row or row.get("parent"):   # a linked Chrome can\'t link others\n        h.send(403, {"error": "Open Print Dammit from your home screen first."})'),
 ('                if r["id"] == body["id"]:\n', '                if body["id"] in (r["id"], r.get("parent")) and not r.get("off"):   # a phone takes its Chrome with it\n')]
p = Path("devices.py"); s = p.read_text(encoding="utf-8")
for a, b in E:
    if b in s: continue
    if s.count(a) != 1: sys.exit(f"found {s.count(a)} times: {a[:60]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8"); print("patched")
