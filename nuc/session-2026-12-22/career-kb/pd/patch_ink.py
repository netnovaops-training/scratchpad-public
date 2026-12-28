#!/usr/bin/env python3
"""patch_ink.py (12-22): purple resume style becomes Black and white; hours and benefits show on each job. Run in ~/print-dammit; safe to run twice."""
import sys
from pathlib import Path
E = {"static/jobs.js": [('["dense", ', '["columns", "Dates on the left", "Dates in their own column, so your eye runs straight down them."], ["dense", '),('["dense", "Full detail", "The most facts on one page. Skills in two columns."]]', '["dense", "Black and white", "Strong black on white, with the most facts on one page."]]'), ('C = ["navy", "teal", "forest", "plum", "brick", "slate"]', 'C = ["black", "navy", "teal", "forest", "brick", "slate"]'),
  ('      ${j.missing ? `<div class="apmeta">Not proven yet: ${esc(j.missing)}</div>` : ""}', '      ${j.hours ? `<div class="apmeta">Hours: ${esc(j.hours)}</div>` : ""}${j.benefits ? `<div class="apmeta">Benefits: ${esc(j.benefits)}</div>` : ""}\n      ${j.missing ? `<div class="apmeta">Not proven yet: ${esc(j.missing)}</div>` : ""}'),
  ('<div class="aptitle">Fit: ${esc(j.match)}%</div>', '<div class="aptitle">${j.general ? "Fit: not scored yet" : `Fit: ${esc(j.match)}%`}</div>')],
 "jobs.py": [('style-(classic|margin|band|path|dense)', 'style-(classic|margin|band|path|columns|dense)'), ('("classic", "margin", "band", "path", "dense")', '("classic", "margin", "band", "path", "columns", "dense")'), ('"navy", "teal", "forest", "plum", "brick", "slate"', '"black", "navy", "teal", "forest", "brick", "slate"')], "static/index.html": [('/jobs.js?v=bt1222', '/jobs.js?v=ink1222')]}
for f, edits in E.items():
    s = Path(f).read_text(encoding="utf-8")
    for a, b in edits:
        if b in s: continue
        if s.count(a) != 1: sys.exit(f"{f}: found {s.count(a)} times: {a[:60]!r}")
        s = s.replace(a, b)
    Path(f).write_text(s, encoding="utf-8")
print("patched")
