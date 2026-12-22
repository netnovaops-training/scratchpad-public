"""ONELINE-12-21 (Jason): "Also search" + every name on one line for everyone: chips say just the name."""
import shutil
B = "/home/user/archive-pd/2026-12-21/"
p = "/home/user/print-dammit/static/find.js"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.js.before-oneline")
a = """ ${p[1]}'s papers</label>"""; b = """ ${p[1]}</label>"""
assert s.count(a) == 1; s = s.replace(a, b); open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/static/find.css"; s = open(p, encoding="utf-8").read(); shutil.copy(p, B + "find.css.before-oneline")
s += ("\n/* ONELINE-12-21: Also search + names on one line */ #scope{flex-wrap:nowrap;gap:6px}"
      " #scope legend{float:none;display:contents} #scope .chip{padding:8px 14px;gap:8px;white-space:nowrap}\n")
open(p, "w", encoding="utf-8").write(s); print("ok")
