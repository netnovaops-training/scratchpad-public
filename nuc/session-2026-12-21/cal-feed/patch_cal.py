# Wire cal.py into app.py: import + GET /cal/<token>.ics before who() (12-21 calendar feed).
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
if "import cal " not in s:
    a = "import find   # noqa: E402"
    assert s.count(a) == 1
    s = s.replace(a, "import cal   # noqa: E402  appointment calendar feeds /cal/<token>.ics (12-21)\n" + a)
    b = "        if devices.front(self, urlparse(self.path).path, NUC):   # /d/<link>, /api/device/verify, per-device manifest\n            return\n        if not self.who():"
    assert s.count(b) == 1
    s = s.replace(b, b.replace("        if not self.who():", "        if cal.front(self, urlparse(self.path).path, NUC):   # /cal/<token>.ics (link is the key)\n            return\n        if not self.who():"))
    open(p, "w", encoding="utf-8").write(s)
print("ok")
