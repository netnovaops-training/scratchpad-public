"""test_reports_page.py - reports_page.py (2026-12-09): list order, names, traversal refused, CSP has no script/img.
Temp folder only. Run: python3 test_reports_page.py"""
import os, sys, tempfile, time, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reports_page as r
tmp = pathlib.Path(tempfile.mkdtemp()); r.DIR = tmp; fails = []
def check(n, ok): print(("PASS " if ok else "FAIL ") + n); ok or fails.append(n)
(tmp / "old-one.html").write_text("<title>Old</title>x"); time.sleep(0.02)
(tmp / "new-one.html").write_text("<title>New &amp; shiny</title>y")
(tmp / "Bad_Name.html").write_text("<title>Bad</title>")
(tmp.parent / "secret.html").write_text("no")
code, body, ct = r.handle_get("/reports/")
check("list 200 html", code == 200 and ct == "text/html")
check("newest first", body.index("New &amp;amp; shiny") < body.index(">Old<") if "New &amp;amp; shiny" in body else body.index("New") < body.index("Old"))
check("bad names not listed", "Bad" not in body)
check("one report served", r.handle_get("/reports/old-one.html")[:2] == (200, b"<title>Old</title>x"))
for bad in ("/reports/../secret.html", "/reports/%2e%2e/secret.html", "/reports/Bad_Name.html", "/reports/sub/x.html",
            "/reports/missing.html", "/reports/.html", "/reports/x.htm"):
    check(f"refused {bad}", r.handle_get(bad)[0] == 404)
check("other paths ignored", r.handle_get("/done") is None and r.handle_get("/reportsx") is None)
(tmp / "old-one.pdf").write_bytes(b"%PDF-1.4 x")
code, body, ct = r.handle_get("/reports/old-one.pdf")
check("pdf served as application/pdf", code == 200 and ct == "application/pdf" and body.startswith(b"%PDF"))
check("pdf linked beside its report", 'href="/tickets/reports/old-one.pdf"' in r.handle_get("/reports/")[1])
check("pdf not listed twice", r.handle_get("/reports/")[1].count("<li>") == 2)
check("CSP blocks script and images", "script-src 'none'" in r.CSP and "img-src 'none'" in r.CSP)
r.DIR = tmp / "nope"; check("missing folder lists empty", "No reports yet" in r.handle_get("/reports")[1])
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
