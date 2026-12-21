"""12-08 batch 4e (Jason: "What about documents", after the Tickets card got "Today: N in, M closed").
The Documents card line was always empty: Paperless answered 400 because Django only allows the host
example.com (PAPERLESS_URL) and the call sent Host 127.0.0.1:8000. Fixed with a Host header; the line is now
"Today: N added · T total" (+ "· K to sort" when the inbox has any). Run on the NUC; anchor checked once."""
from pathlib import Path

v2 = Path.home() / "learning-src/home_v2.py"
s = v2.read_text()
old = '''def _ctx_paperless(tok):
    d = _api("http://127.0.0.1:8000/api/documents/?is_in_inbox=true&page_size=1&fields=id",
             {"Authorization": "Token " + tok})
    n = int(d.get("count") or 0)
    return "Nothing waiting to sort" if not n else f"{n} document{'s' if n != 1 else ''} to sort"
'''
new = '''def _ctx_paperless(tok):
    """12-08: 'Today: N added · T total' (+ inbox). Host must be example.com: Django refuses 127.0.0.1 (400)."""
    h = {"Authorization": "Token " + tok, "Host": "example.com", "X-Forwarded-Proto": "https"}
    base = "http://127.0.0.1:8000/api/documents/?page_size=1&fields=id"
    total = int(_api(base, h).get("count") or 0)
    today = int(_api(base + "&added__date__gte=" + time.strftime("%Y-%m-%d"), h).get("count") or 0)
    inbox = int(_api(base + "&is_in_inbox=true", h).get("count") or 0)
    return f"Today: {today:,} added \\u00b7 {total:,} total" + (f" \\u00b7 {inbox} to sort" if inbox else "")
'''
assert s.count(old) == 1, s.count(old)
v2.write_text(s.replace(old, new))
print("documents today wired")
