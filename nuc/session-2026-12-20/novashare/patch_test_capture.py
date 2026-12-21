"""patch_test_capture.py (2026-12-20): test_capture.py now expects a saved page to be refused (415), not printed."""
from pathlib import Path

p = Path("test_capture.py")
t = p.read_text()
old = t[t.index("# --- SingleFile-style page capture"):t.index("# --- a plain file")]
new = '''# --- SingleFile-style page capture: 2026-12-20 (Jason) saved web pages are never kept
page = b"<!doctype html><title>Bank statement view</title><p>signed-in content</p>"
n_before, posted_before = len(filed), len(posted)
r = cap(kj, files={"file": ("Bank statement.html", page, "text/html")}, data={"url": "https://bank.example.invalid/acct"})
check("page capture -> 415, not kept", r.status_code == 415 and r.json().get("ok") is False)
check("CORS answer for the extension origin", r.headers.get("access-control-allow-origin") == EXT)
check("nothing filed for a web page", len(filed) == n_before)
check("no print to PDF and the link not fetched instead", len(posted) == posted_before)

'''
p.write_text(t.replace(old, new))
print("test updated")
