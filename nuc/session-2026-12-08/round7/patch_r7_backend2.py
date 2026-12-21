"""patch_r7_backend2.py - 12-08: /beta/api/new also takes P0 (the dialog offers "P0 (drop everything)") and the
dialog's "What is wrong" text as the ticket's Issue (1500 chars max). Run on the NUC."""
import pathlib
p = pathlib.Path.home() / "learning-src/beta_preview.py"
s = p.read_text(encoding="utf-8")
pairs = [('''    if pri not in ("P1", "P2", "P3") or cat not in tl.CATS:''', '''    issue = re.sub(r"\s+", " ", str(body.get("issue") or "")).strip()
    if len(issue) > ANSWER_MAX:
        return _err(400, f"keep 'What is wrong' under {ANSWER_MAX} characters")
    if pri not in ("P0", "P1", "P2", "P3") or cat not in tl.CATS:'''),
         ('''        name = tl.new(pri, cat, title, area="All / Inbox / Added from the page")''',
          '''        name = tl.new(pri, cat, title, issue=issue, area="All / Inbox / Added from the page")'''),
         ('''    """A new open ticket from the page: title + priority P1-P3 + category; returns its number."""''',
          '''    """A new open ticket from the page: title, priority P0-P3, category, optional issue text; returns its number."""''')]
for a, b in pairs:
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
