"""patch_progress.py - one-off: Lighthouse rocket next to the priority bolt on /todo/progress, plus a Speed sort."""
import pathlib

p = pathlib.Path.home() / "learning-src/progress_page.py"
s = p.read_text()
reps = [
    ("import tickets_time as tt  # noqa: E402  (4b: stopwatch + growth)\n",
     "import tickets_time as tt  # noqa: E402  (4b: stopwatch + growth)\n"
     "import tickets_perf as tp  # noqa: E402  (2026-12-07: Lighthouse speed badge)\n"),
    ('"sec": tv.sec_score(t), "pri": tv.pri_score(t),',
     '"sec": tv.sec_score(t), "pri": tv.pri_score(t), "speed": (tp.perf(t) or {}).get("perf"),'),
    (' {k:"pri",label:"Priority",dflt:-1,get:r=>r.pri},\n',
     ' {k:"pri",label:"Priority",dflt:-1,get:r=>r.pri},\n {k:"speed",label:"Speed",dflt:1,get:r=>r.speed==null?999:r.speed},\n'),
    ('const b=el("td","c-pri");b.append(badge(r.pri,"pri"));',
     'const b=el("td","c-pri");b.append(badge(r.pri,"pri"));if(r.speed!=null)b.append(speedBadge(r.speed));'),
    ('function bar(p){',
     '/* 2026-12-07: Lighthouse performance of the ticket\'s page (Chrome, mobile, signed out); bands 90/50 as Lighthouse.\n'
     '   Text + aria-label carry the number, so the colour is never the only signal. */\n'
     'function speedBadge(n){const s=el("span","sc");const [bg,fg]=n>=90?["#2e7d32","#fff"]:n>=50?["#b45309","#fff"]:["#b71c1c","#fff"];\n'
     ' s.style.background=bg;s.style.color=fg;s.style.marginInlineStart="4px";s.textContent="\\u{1F680}\\uFE0E "+n;\n'
     ' s.setAttribute("aria-label","Page speed "+n+" of 100 (Lighthouse, signed out)");return s}\n'
     'function bar(p){'),
    ('<option value="pri">Priority</option>', '<option value="pri">Priority</option><option value="speed">Speed (slowest first)</option>'),
]
for a, b in reps:
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)
p.write_text(s)
print("patched")
