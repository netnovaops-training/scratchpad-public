p = "/home/user/print-dammit/static/cam.js"; s = open(p, encoding="utf-8").read()
a = "    if (q.span < 35 || e < 0.004) return"; b = "    if (q.span < 35) return"
assert s.count(a) == 1; s = s.replace(a, b); open(p, "w", encoding="utf-8").write(s); print("ok")
