#!/usr/bin/env python3
"""patch_todo_api.py - add the /t/<ID> case view (case_page.py) to todo_api.py. Writes todo_api.py.new; the swap is
done by hand after `python3 -m py_compile`. Idempotent: refuses if case_page is already wired in."""
import pathlib
import sys

src = pathlib.Path(sys.argv[1])
text = src.read_text(encoding="utf-8")
if "case_page" in text:
    sys.exit("already patched")

imp_old = "except Exception:\n    progress_page = None\n"
imp_new = imp_old + (
    "try:\n"
    "    import case_page              # v2 part 4b (2026-12-06): /t/<ID> case view; a broken module must not take /todo down\n"
    "except Exception:\n"
    "    case_page = None\n")
route_old = "        elif done_page and done_page.handle_get(path, TZ):\n"
route_new = (
    "        elif case_page and case_page.handle_get(path):\n"
    "            # P2-OPS-ticket-system-v2-parts-1-n part 4b: one ticket as a case view, see case_page.py (read-only)\n"
    "            self.send(*case_page.handle_get(path), csp=case_page.CSP)   # strict: no inline script\n"
    + route_old)
for old in (imp_old, route_old):
    if text.count(old) != 1:
        sys.exit(f"anchor not found exactly once: {old!r}")
text = text.replace(imp_old, imp_new).replace(route_old, route_new)
src.with_name(src.name + ".new").write_text(text, encoding="utf-8")
print("wrote", src.with_name(src.name + ".new"))
