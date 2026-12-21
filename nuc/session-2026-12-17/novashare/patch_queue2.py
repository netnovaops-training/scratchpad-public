"""12-17 queue fix part 2: rows being sent go ABOVE the waiting rows (browser test: waiting rows were drawn first)."""
import pathlib
p = pathlib.Path("atomic_ui.py"); s = p.read_text()
R = [("  b.textContent = name; li.append(b, s, bar); $('list').appendChild(li); return {li, s, bar}; }",
      "  b.textContent = name; li.append(b, s, bar);\n"
      "  const w = $('list').querySelector('li.wait');   // 12-17: sent/sending rows above the waiting ones\n"
      "  if (w) $('list').insertBefore(li, w); else $('list').appendChild(li); return {li, s, bar}; }"),
     ("    const w = row(label(rec)); w.bar.remove(); w.s.textContent = 'Waiting. ';",
      "    const w = row(label(rec)); w.li.className = 'wait'; w.bar.remove(); w.s.textContent = 'Waiting. ';")]
for a, b in R:
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)
p.write_text(s); print("patched")
