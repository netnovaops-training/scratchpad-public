"""Offline checks for notes.py: details, safe links, own notes only, stale summaries."""
import json, sys, tempfile, time, types
from pathlib import Path
import notes as N
import notes_sum as S
bad = 0
def ok(name, c):
    global bad
    bad += not c
    print("ok  " if c else "FAIL", name)
T = """HEALTHY KIDS FAIR
Saturday, January 9, 2027 at 10:00 am - 2:00 pm
1200 S Decatur Blvd, Las Vegas, NV 89102
Call 555-0128 or 702.555.0134. Email help@kidsfair.org
Sign up at www.kidsfair.org/signup. or https://nv.gov/kids?x=1
Fee $15.00 per month, due 01/05/2027. Case 1234567890123
"""
d = N.find_details(T, ["https://kidsfair.org/qr?id=9", "WIFI:T:WPA;S:Fair;P:x;;", "javascript:alert(1)"])
ok("links once each, QR first", [x["href"] for x in d["links"]] == ["https://kidsfair.org/qr?id=9", "https://www.kidsfair.org/signup", "https://nv.gov/kids?x=1"])
ok("one phone, not the case number", [x["text"] for x in d["phones"]] == ["555-0128"])
ok("email", d["emails"][0]["href"] == "mailto:help@kidsfair.org" and len(d["emails"]) == 1)
ok("date with time", any("10:00 am - 2:00 pm" in x for x in d["dates"]) and "01/05/2027" in d["dates"])
ok("address", d["addresses"][0]["text"].startswith("1200 S Decatur Blvd"))
ok("money", d["money"][0].startswith("$15.00"))
ok("non-web codes are words only", len(d["codes"]) == 2)
for u in ("javascript:alert(1)", "data:text/html,x", "https://user:pw@evil.com", "https://127.0.0.1/", "http://localhost", "https://a b.com", 'https://x.com/"onclick=1'):
    ok("refused " + u, N.href(u) is None)
ok("title", N.guess_title(T, 0) == "HEALTHY KIDS FAIR")
ok("title falls back to date", N.guess_title("|| -- 12", 0).startswith("Scan "))
md = N.to_md({"title": "A](x) <b>", "at": 0, "pages": 1, "text": T}, d, ["Fair on January 9."])
ok("md has tappable links and all words", "](<https://nv.gov/kids?x=1>)" in md and T.strip() in md and "# Ax b" in md)
ok("html escapes", "<script>" not in N.to_html({"title": "<script>", "at": 0, "pages": 1, "text": "<script>"}, d, ["<script>"]))
ok("grounded keeps true, drops made up", S.grounded("The kids fair is Saturday, January 9, 2027.", T) and not S.grounded("The kids fair is January 12.", T) and not S.grounded("You must bring your passport and birth certificate.", T))
N.DIR = Path(tempfile.mkdtemp())
main = sys.modules["__main__"]; main.NAMES = {"mom@x": "Mom", "j@x": "Jason", "z@x": "Zanetta"}
class R:
    def __init__(s, path=""): s.path = path
    def send(s, code, body, *a): s.code, s.body = code, body
nid = "a" * 16; f = N.DIR / "mom" / nid; f.mkdir(parents=True)
n = {"id": nid, "at": int(time.time()), "title": "Mom paper", "named": False, "state": "done", "pages": 1, "text": T, "qr": []}
N.save_note(f, n)
def g(path, who): r = R(path); N.get(r, path.partition("?")[0], who); return r
def p(act, b, who): r = R(); N.post(r, "/api/notes/" + act, b, who); return r
ok("Mom sees hers", g("/api/notes", "mom@x").body["total"] == 1)
for who in ("j@x", "z@x"):
    ok(who + " sees none", g("/api/notes", who).body["total"] == 0)
    for s in ("", ".md", ".pdf", "/p01.jpg"): ok(f"{who} blocked {s or 'note'}", g(f"/api/notes/{nid}{s}", who).code == 404)
    for a in ("edit", "again", "delete"): ok(f"{who} blocked {a}", p(a, {"id": nid, "text": "x"}, who).code == 404)
ok("stranger 403", g("/api/notes", "x@x").code == 403)
ok("path tricks", p("delete", {"id": "../jason"}, "mom@x").code == 404 and g("/api/notes/../../x", "mom@x").code == 404)
ok("search", g("/api/notes?q=decatur+kids", "mom@x").body["total"] == 1 and g("/api/notes?q=zebra", "mom@x").body["total"] == 0)
(f / "sum.json").write_text(json.dumps({"sha": N.sha(T), "points": ["Short."]}))
ok("short version shows", g(f"/api/notes/{nid}", "mom@x").body["short"] == ["Short."])
ok("edit drops the old short version", p("edit", {"id": nid, "title": "", "text": "Call 555-0129"}, "mom@x").body["short"] == [])
ok("file private and current", "555-0199" in (f / "note.md").read_text())
ok("delete", p("delete", {"id": nid}, "mom@x").code == 200 and not f.exists())
import rebuild as B
for t in ('www.x.com" onload="alert(1)', "https://x.com/'><script>1</script>", 'a <img src=x onerror=1> https://ok.com/a?b=1&c="2"', "javascript:alert(1)", "**<b>x</b>**"):
    h = B.inline(t); import html.parser
    class Pz(html.parser.HTMLParser):
        bad = False
        def handle_starttag(s, tag, attrs): s.bad |= tag not in ("a", "b") or any(k != "href" or not v.startswith("https://") for k, v in attrs)
    z = Pz(); z.feed(h); ok("rebuilt PDF text can't carry code: " + t[:28], not z.bad)
ok("nothing can load in a rebuilt PDF", "default-src 'none'" in B.clean("t", "x") and B.clean("<script>", "x").count("<script>") == 0)
for name, big in (("e-mail", "a." * 60000), ("link", "www." + "a" * 100000), ("dots", "a.b." * 30000), ("date", "Monday, " * 15000), ("address", "1 A" + "a b" * 40000), ("date and blank lines", "January 9" + "\n" * 100000), ("date and spaces", ("January 9" + " " * 3000 + "\n") * 30), ("tabs", "Monday,\t \t" * 12000)):
    t0 = time.time(); N.find_details(big); ok(f"rigged {name} text is quick ({time.time() - t0:.2f} s)", time.time() - t0 < 1.5)
print("failures:", bad); sys.exit(bool(bad))
