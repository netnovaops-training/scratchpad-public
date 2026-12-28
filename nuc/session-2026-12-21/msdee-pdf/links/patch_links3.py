# 12-22: a site that blocks the printer's browser too (AP News: 403) gets a plain next step instead of
# "Couldn't turn this into a PDF."
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
a = '''        if isinstance(e, LinkError):
            msg = str(e)
'''
if "take a screenshot" not in s:
    assert s.count(a) == 1
    s = s.replace(a, a + '''        elif job[0] == "url":
            msg = "That website won't let the printer open it. Take a screenshot of it and share that instead."
''')
    open(p, "w", encoding="utf-8").write(s)
print("ok")
