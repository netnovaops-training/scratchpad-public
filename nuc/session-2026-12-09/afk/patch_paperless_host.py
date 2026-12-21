# 12-09 afk #8: Paperless (PAPERLESS_URL set, no ALLOWED_HOSTS) rejects Host 127.0.0.1 with 400 DisallowedHost
# (232 log lines / 2 h) but accepts localhost. /home's up-check and Documents card used 127.0.0.1:8000.
import pathlib
p = pathlib.Path.home() / "learning-src/home_v2.py"
s = p.read_text()
assert s.count("http://127.0.0.1:8000/") == 2, s.count("http://127.0.0.1:8000/")
(p.parent / "home_v2.py.bak-pphost-20261209").write_text(s)
p.write_text(s.replace("http://127.0.0.1:8000/", "http://localhost:8000/"))
print("patched 2")
