"""patch_reports_page.py - run in ~/learning-src on the NUC: reports may show their own .webp screenshots (12-09)."""
p = "reports_page.py"; s = open(p).read()
rep = [
 ("Files: ~/nuc-homelab/reports/<name>.html", "Files: ~/nuc-homelab/reports/<name>.html (+ <name>-<n>.webp screenshots)"),
 ("D:/scratchpad/tools/publish_report.py, which strips pictures and scripts first.",
  "D:/scratchpad/tools/publish_report.py, which strips scripts and outside pictures first."),
 ('    GET /reports/<name>.pdf       its PDF, made by the Pi studio MCP (Jason 12-09: "my cloud container ... add them in")\n'
  "Every report is sent with a CSP that allows no script and no images: a report is text and tables only.",
  '    GET /reports/<name>.pdf       its PDF, made by the Pi Gotenberg (Jason 12-09: "my cloud container ... add them in")\n'
  '    GET /reports/<name>-<n>.webp  a screenshot the report shows (Jason 12-09: "add screenshots that are already saved")\n'
  "Every report is sent with a CSP that allows no script and only images from this site."),
 (r'\.(?:html|pdf)")', r'\.(?:html|pdf|webp)")'),
 ("img-src 'none'", "img-src 'self'"),
 ('return 200, p.read_bytes(), ("application/pdf" if name.endswith(".pdf") else "text/html")',
  'return 200, p.read_bytes(), TYPES[name.rsplit(".", 1)[1]]'),
 ("TITLE = re.compile", 'TYPES = {"html": "text/html", "pdf": "application/pdf", "webp": "image/webp"}\nTITLE = re.compile'),
]
for a, b in rep:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, "w").write(s)
t = "test_reports_page.py"; s = open(t).read()
a = """check("CSP blocks script and images", "script-src 'none'" in r.CSP and "img-src 'none'" in r.CSP)"""
assert s.count(a) == 1
s = s.replace(a, """check("CSP blocks script, images only from this site", "script-src 'none'" in r.CSP and "img-src 'self'" in r.CSP)
(tmp / "old-one-1.webp").write_bytes(b"RIFFxxxxWEBP")
check("webp served as image", r.handle_get("/reports/old-one-1.webp")[2] == "image/webp")
check("svg refused", r.handle_get("/reports/a.svg")[0] == 404)
check("webp not listed", "webp" not in r.handle_get("/reports/")[1])""")
open(t, "w").write(s)
print("patched")
