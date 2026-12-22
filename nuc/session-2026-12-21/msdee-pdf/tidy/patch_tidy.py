# 12-22: start the print-list tidy-up thread (tidy.py) when the app starts; add tidy.py to the image.
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
if "tidy.start" not in s:
    a = '    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()'
    assert s.count(a) == 1
    s = s.replace(a, '    import tidy   # print list tidy-up: saved + findable + in memory, then off the list after 2 h (12-22)\n'
                     '    tidy.start(sys.modules[__name__])\n' + a)
    open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/Dockerfile"
s = open(p, encoding="utf-8").read()
if " tidy.py " not in s:
    assert s.count(" cal.py /app/") == 1
    s = s.replace(" cal.py /app/", " cal.py tidy.py /app/")
    open(p, "w", encoding="utf-8").write(s)
print("ok")
