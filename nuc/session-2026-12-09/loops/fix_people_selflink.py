"""fix_people_selflink.py - part 2/7 loop fix in ~/learning-src/cards.py (2026-12-09).

The "Where sign-in takes each person" list on Jason's notes page linked /jason/, which Caddy redirects to
/jason/notes/, the page the list is on: a link that loops back (crawl found it). Jason's landing now goes straight to
/jason/notes/ (Caddyfile.nuc map + landing.json), and this patch shows the row for the page you are on as plain text
"(this page)" instead of a link.

  python3 fix_people_selflink.py              patch the source (cards.py, where the arrow is written as \\u2192)
  python3 fix_people_selflink.py <page.html>  patch an already built page in place (the arrow is a real character)
Re-run safe: skips when the marker comment is already there.
Why the built page too: Jason's page has not rebuilt since 11-14 (rclone "directory not found"), so a cards.py fix
alone would not show until that is repaired.
"""
import sys
from pathlib import Path

BUILT = len(sys.argv) > 1
p = Path(sys.argv[1]) if BUILT else Path.home() / "learning-src/cards.py"
t = p.read_text(encoding="utf-8")
ARROW = "→" if BUILT else "\\u2192"
OLD = ("      const a = document.createElement('a'); a.href = r.page; a.textContent = r.page; a.style.color = 'var(--iris)';\n"
       "      row.append(r.name + ' " + ARROW + " ', a); land.append(row); }")
NEW = ("      // 12-09 loop fix: the row for the page you are on was a link back to itself; show it as text.\n"
       "      if (new URL(r.page, location.href).pathname === location.pathname) {\n"
       "        row.append(r.name + ' " + ARROW + " ' + r.page + ' (this page)'); land.append(row); continue; }\n" + OLD)
if "12-09 loop fix" in t:
    print("already applied")
else:
    assert t.count(OLD) == 1, f"expected 1 match, found {t.count(OLD)}"
    p.write_text(t.replace(OLD, NEW), encoding="utf-8")
    print("patched", p.name)
