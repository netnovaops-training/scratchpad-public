# app.py: answer HEAD for /cal/<token>.ics (Proton/Google may check before GET); other HEADs stay 501 as before.
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
if "def do_HEAD" not in s:
    a = "    def do_GET(self):\n"
    assert s.count(a) == 1
    s = s.replace(a, "    def do_HEAD(self):\n        \"\"\"Only the calendar feeds answer HEAD (12-21).\"\"\"\n"
                     "        if not cal.front(self, urlparse(self.path).path, NUC):\n            self.send_error(501)\n\n" + a)
    open(p, "w", encoding="utf-8").write(s)
print("ok")
