#!/usr/bin/env python3
"""patch_about.py (12-22): what workers say about the company, on each job. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"static/jobs.js": [('      ${j.missing ? `<div class="apmeta">Not proven yet: ${esc(j.missing)}</div>` : ""}', """      ${j.about ? `<details class="apmore2"><summary>Is this company a good fit? ${esc(j.about.line)}</summary>${j.about.watch.length ? `<p><b>Watch for</b></p><ul>${j.about.watch.map(w => `<li>${esc(w.what)}. <b>Ask:</b> ${esc(w.ask)}<br><span class="meta">\u201c${esc(w.quote)}\u201d ${/^https:/.test(w.link) ? `<a href="${esc(w.link)}" target="_blank" rel="noopener noreferrer">${esc(w.site)}</a>` : esc(w.site)}</span></li>`).join("")}</ul>` : ""}${j.about.good.length ? `<p><b>Good signs</b></p><ul>${j.about.good.map(w => `<li>${esc(w.what)}<br><span class="meta">\u201c${esc(w.quote)}\u201d ${esc(w.site)}</span></li>`).join("")}</ul>` : ""}<p class="meta">These are other people\u2019s opinions, found by company name. Make sure it is the same company. Read more: ${j.about.read.filter(w => /^https:/.test(w.link)).map(w => `<a href="${esc(w.link)}" target="_blank" rel="noopener noreferrer">${esc(w.site)}</a>`).join(", ")}</p></details>` : ""}
      ${j.missing ? `<div class="apmeta">Not proven yet: ${esc(j.missing)}</div>` : ""}""")], "static/index.html": [("/jobs.js?v=vw1222", "/jobs.js?v=ab1222")]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
