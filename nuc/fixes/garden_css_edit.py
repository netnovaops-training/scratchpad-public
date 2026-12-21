"""Garden for All library page: clearer white space between book cards (Jason, 2026-11-24:
"there needs to be white space between each book"). Run on the NUC from ~/learning-src.

Before: .shelf had gap:24px, but the cream cards sat on a cream panel with a faint border, so
the space between them did not read as space. After: a wider, responsive gap, a soft shadow so
each card stands apart, and room under the last card. Measured with garden_shot.py."""
p = "garden_page.py"
s = open(p).read()
old = ".shelf{{display:grid;gap:24px}}\n"
new = (".shelf{{display:grid;gap:clamp(28px,4vw,40px)}}  /* 2026-11-24: wider space between books (was 24px) */\n")
assert s.count(old) == 1
s = s.replace(old, new)
old = "border:1px solid var(--line);border-radius:14px;padding:12px}}"
new = ("border:1px solid var(--line);border-radius:14px;padding:12px;\n"
       "  box-shadow:0 2px 10px rgba(31,42,28,.10)}}")
assert s.count(old) == 1
s = s.replace(old, new)
old = "section{{background:var(--paper);border-radius:18px;padding:18px 16px 8px;"
new = "section{{background:var(--paper);border-radius:18px;padding:18px 16px 24px;"
assert s.count(old) == 1
s = s.replace(old, new)
open(p, "w").write(s)
print("edited")
