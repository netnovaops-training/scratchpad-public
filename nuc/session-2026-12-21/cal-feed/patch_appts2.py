# 12-22: let find.py's fixed static list serve appts.js / appts.css.
p = "/home/user/print-dammit/find.py"
s = open(p, encoding="utf-8").read()
a = '"/wandworker.js"):'
if "/appts.js" not in s:
    assert s.count(a) == 1
    s = s.replace(a, '"/wandworker.js", "/appts.js", "/appts.css"):', 1)
    open(p, "w", encoding="utf-8").write(s)
print("ok")
