"""patch_r4.py - round 4 (2026-12-07) edits to two NUC files; backups in /tmp/*.bak-r4. Run on the NUC.
1. todo_api.py: call beta_preview.handle_get ONCE per request (WAS twice: check, then call; a PDF would build twice).
2. closed_pdf.py: an open ticket gets "Where it stands" (the brief summary passed in as c["_brief"]) instead of
   "What changed / No closing note was written."
"""
import pathlib
import shutil

L = pathlib.Path.home() / "learning-src"


def patch(name, old, new):
    """Replace one exact unique block in learning-src/<name>, after a backup."""
    p = L / name
    shutil.copy(p, f"/tmp/{name}.bak-r4")
    s = p.read_text()
    assert s.count(old) == 1, (name, old[:50])
    p.write_text(s.replace(old, new))
    print("patched", name)


patch("todo_api.py", '''        elif beta_preview and beta_preview.handle_get(path):
            # 2026-12-07: the beta ticket app preview (real rows, fake writes), see beta_preview.py
            self.send(*beta_preview.handle_get(path), csp=beta_preview.CSP)''',
      '''        elif beta_preview and (bp := beta_preview.handle_get(path)):
            # 2026-12-07: the beta ticket app preview (real rows, fake writes), see beta_preview.py. Called ONCE
            # (round 4: WAS check-then-call, which would build a ticket PDF twice).
            self.send(*bp, csp=beta_preview.CSP)''')
patch("closed_pdf.py", '''           " ".join(chips), ":::", "", "::: changed", "## What changed", ""]
    out.append(f"**{one_line(closed, 1500)}**" if closed else "_No closing note was written._")
    out.append(":::")''',
      '''           " ".join(chips), ":::", "", "::: changed", "## What changed" if c["closed"] else "## Where it stands", ""]
    # Round 4 (12-07): open tickets can be downloaded too (beta app); their block is the short summary.
    if c["closed"]:
        out.append(f"**{one_line(closed, 1500)}**" if closed else "_No closing note was written._")
    else:
        out.append(f"**{one_line(c.get('_brief') or f.get('Issue', ''), 1500)}**")
    out.append(":::")''')
