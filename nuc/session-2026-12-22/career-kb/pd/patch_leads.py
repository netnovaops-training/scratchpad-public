"""patch_leads.py (12-22): "New jobs from your email" list on My jobs."""
import shutil
from pathlib import Path
p = Path.home() / "print-dammit/static/index.html"; shutil.copy2(p, Path.home() / "archive-pd/2026-12-22/index.html.before-leads"); t = p.read_text(encoding="utf-8")
for a, b in (('<p class="meta jbsay"', '<details class="banner jbleads" hidden><summary>&#128236; New jobs from your email</summary><div></div></details><p class="meta jbsay"'), ("/jobs.js?v=jb1222c", "/jobs.js?v=jb1222d"), ("/jobs.css?v=jb1222b", "/jobs.css?v=jb1222d")):
    assert t.count(a) == 1, (a, t.count(a)); t = t.replace(a, b)
p.write_text(t, encoding="utf-8"); print("patched")
