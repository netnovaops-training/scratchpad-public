p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
R = [("    if (q.glare > 0.08) return", "    if (q.paper < 235 && q.glare > 0.04) return"),
     ("    const q = c.q || {}, e = sharp(c);\n", "    const q = c.q || {}, e = sharp(c); d.dataset.sharp = e.toFixed(4);\n")]
for a, b in R:
    assert s.count(a) == 1, a; s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s); print("ok")
