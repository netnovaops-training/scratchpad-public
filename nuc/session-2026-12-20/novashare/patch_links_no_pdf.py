"""patch_links_no_pdf.py (2026-12-20, Jason: "Don't print the links to PDF we are pulling them").
A shared link to an ordinary web page is no longer printed to PDF (readable text or Chromium) and filed in Paperless.
Links Novashare can pull still work: videos/songs (link_route / yt_share), magnets, onion, and links straight to a file
(_direct_file). A plain page answers "not kept" with an Open-the-page link. Text shared with no link is unchanged.
Run in ~/nuc-homelab/intake (or a copy). Backup: share.py.before-links-no-pdf-1220. Refuses to run twice."""
import pathlib
import shutil
import sys

S = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "share.py"
s = S.read_text()
assert "LINK_NOT_KEPT" not in s, "already patched"
anchor = """            else:
                info = got[1] if safe else None
"""
assert s.count(anchor) == 1, "anchor not found once"
s = s.replace(anchor, """            elif safe:
                # 2026-12-20 Jason: "Don't print the links to PDF we are pulling them." A page link is no longer
                # printed (readable text / Chromium) into Paperless; only links Novashare can pull are kept (above).
                results.append({"name": link, "status": "refused", "open": safe, "why": LINK_NOT_KEPT})
""" + anchor)
const = 'GOTENBERG = os.environ.get("GOTENBERG_URL", "").rstrip("/")\n'
assert s.count(const) == 1
s = s.replace(const, const + 'LINK_NOT_KEPT = ("links to web pages are not saved as PDFs; Novashare keeps the files, songs and videos '
              'it can pull from a link. To keep this page, save it as a PDF and share the PDF")\n')
shutil.copy2(S, S.with_name("share.py.before-links-no-pdf-1220"))
S.write_text(s)
print("patched", S)


def patch_tests(root: pathlib.Path) -> None:
    """Old checks said "a page link becomes a PDF"; now a page link is answered "not kept" and nothing is printed."""
    t = root / "test_t0889_step4.py"
    s = t.read_text()
    a = s.index('ART = "https://news.test/story"')
    b = s.index('link_probe.fetch = fake_fetch\n\nDEAD')
    s = s[:a] + '''# 2026-12-20 Jason: "Don't print the links to PDF we are pulling them." A page link is looked at (probe) only.
for page in ("https://news.test/story", "https://news.test/long", "https://gemini.google.com/share/abc123"):
    cl, rows = post(page, {"url": page, "status": 200, "content_type": "text/html", "filename": None})
    check(f"page link {page} -> probe only, nothing printed or fetched", [x[0] for x in cl], ["probe"])
    check(f"page link {page} -> not kept, with an Open link", (rows[0]["status"], rows[0].get("open")), ("refused", page))
    check(f"page link {page} -> says why", "not saved as PDFs" in rows[0]["why"], True)
''' + s[b + len('link_probe.fetch = fake_fetch\n'):]
    s = s.replace('check("no answer -> pdf path (never dropped)", [x[0] for x in cl], ["probe", "pdf"])',
                  'check("no answer -> not kept, no pdf", ([x[0] for x in cl], rows[0]["status"]), (["probe"], "refused"))')
    s = s.replace('check("404 pdf -> pdf path, not fetch", [x[0] for x in cl], ["probe", "pdf"])',
                  'check("404 pdf -> not kept, not fetched, no pdf", ([x[0] for x in cl], rows[0]["status"]), (["probe"], "refused"))')
    t.write_text(s)

    t = root / "test_t1067_blocked.py"
    s = t.read_text()
    for old, new in [
        ('check("blocked row says what works", "blocks servers" in r[0]["why"] and "Try again later" not in r[0]["why"])',
         'check("blocked row says what works", "not saved as PDFs" in r[0]["why"] and "Try again later" not in r[0]["why"])'),
        ('check("blocked HEAD but the printer got the real page -> filed", r[0]["status"] == "filed" and state["filed"] == 1)',
         'check("12-20: a readable page is not printed either -> refused, nothing filed", r[0]["status"] == "refused"\n'
         '      and state["filed"] == 0 and r[0].get("open") == URL)'),
        ('check("not blocked + printer fails -> old error kept", r[0]["status"] == "error"\n'
         '      and "could not be printed" in r[0]["why"] and "open" not in r[0])',
         'check("12-20: not blocked page -> not kept, Open link, no error", r[0]["status"] == "refused"\n'
         '      and r[0].get("open") == "https://example.com/a" and not any(x.get("status") == "kept" for x in r))'),
    ]:
        assert s.count(old) == 1, old[:60]
        s = s.replace(old, new)
    t.write_text(s)

    t = root / "test_t0889_share.py"
    s = t.read_text()
    old = 'c.post("/share", data={"url": "https://example.com/article"}, headers=H)\ncheck("non-YouTube still pdf", calls, [("pdf", "https://example.com/article")])'
    assert s.count(old) == 1
    s = s.replace('check("off -> pdf path", calls, [("pdf", YT)])', 'check("12-20: off -> no pdf", calls, [])')
    s = s.replace(old, 'r = c.post("/share", data={"url": "https://example.com/article"}, headers=H)\n'
                  'check("12-20: non-YouTube page -> no pdf, not kept", (calls, r.json()[0]["status"]), ([], "refused"))')
    t.write_text(s)


if __name__ == "__main__" and "--tests" in sys.argv:
    patch_tests(S.parent)
    print("tests patched")
