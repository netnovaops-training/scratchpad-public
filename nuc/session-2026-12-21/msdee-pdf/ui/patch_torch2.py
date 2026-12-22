"""TORCH-12-21b (Jason: "just turn them on anyways"): always try the light, even if the phone doesn't list it
(Samsung can report it late); try again after 1 s; button always shown so it can be turned off."""
p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
a = '    if (!tr || !(tr.getCapabilities?.() || {}).torch) { b.hidden = true; return; }\n'
b = '    if (!tr) return;\n'
assert s.count(a) == 1; s = s.replace(a, b)
a = '    try { await tr.applyConstraints({advanced: [{torch: on}]}); } catch {}\n'
b = ('    try { await tr.applyConstraints({advanced: [{torch: on}]}); } catch {}\n'
     '    if (!flip) setTimeout(() => tr.readyState === "live" && tr.applyConstraints({advanced: [{torch: on}]}).catch(() => {}), 1000);\n')
assert s.count(a) == 1; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
