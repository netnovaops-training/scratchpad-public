#!/usr/bin/env python3
"""patch_todo_api_beta.py - add the /beta/ preview route to ~/learning-src/todo_api.py (2026-12-07). Refuses to patch
twice or when an anchor is missing. The caller backs up todo_api.py first."""
import pathlib
import sys

p = pathlib.Path.home() / "learning-src" / "todo_api.py"
t = p.read_text(encoding="utf-8")
if "beta_preview" in t:
    sys.exit("already patched")
imp_anchor = "    import case_page"
route_anchor = "        elif progress_page and progress_page.handle_get(path):"
if t.count(imp_anchor) != 1 or t.count(route_anchor) != 1:
    sys.exit("anchor not found exactly once")
i = t.index(imp_anchor)
line_start = t.rfind("\n", 0, i) + 1
block_start = t.rfind("\ntry:", 0, line_start)
imp = ("try:\n    import beta_preview          # 2026-12-07: /tickets/beta/ preview (P2-UI-one-ticket-app-beta 2/8); "
       "broken = hidden\nexcept Exception:\n    beta_preview = None\n")
t = t[:block_start + 1] + imp + t[block_start + 1:]
route = ("        elif beta_preview and beta_preview.handle_get(path):\n"
         "            # 2026-12-07: the beta ticket app preview (real rows, fake writes), see beta_preview.py\n"
         "            self.send(*beta_preview.handle_get(path), csp=beta_preview.CSP)\n")
t = t.replace(route_anchor, route + route_anchor, 1)
p.write_text(t, encoding="utf-8")
print("patched")
