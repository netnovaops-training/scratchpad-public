"""patch_no_web_pages.py (2026-12-20): Novashare keeps no saved web pages (Jason 12-20: "Delete, never keep").

app.route_file (every door: /upload, /share, /up/finish, /capture all end there) refuses .html/.htm/.mht/.mhtml/
.webarchive with 415 and deletes the bytes first, so share's failure keeper has nothing to put in .failed.
capture.py no longer prints a SingleFile page to PDF; the page is dropped, and the link is NOT sent on instead
(that would print the same page). Shared links (text URLs) are unchanged: see the report.
usage: python3 patch_no_web_pages.py INTAKE_DIR   (each replacement must match exactly once)
"""
import pathlib, sys

root = pathlib.Path(sys.argv[1])
EDITS = {
    "app.py": [
        ('VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".ts", ".3gp"}\n',
         'VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".ts", ".3gp"}\n'
         '# 2026-12-20 (Jason: saved web pages are never kept): refused at route_file, the one place every door files.\n'
         'WEB_PAGE_EXT = {".html", ".htm", ".mht", ".mhtml", ".webarchive", ".xhtml", ".shtml"}\n'),
        ('    who = _person(email)\n    digest = sha256(tmp)\n',
         '    who = _person(email)\n'
         '    if pathlib.PurePosixPath(name).suffix.lower() in WEB_PAGE_EXT:\n'
         '        tmp.unlink(missing_ok=True)   # deleted here, so no door keeps it in .failed either\n'
         '        say(f"web page from {who or \'unmapped\'} refused (never kept)")\n'
         '        raise HTTPException(415, "Saved web pages are not kept. Send the PDF, picture or file itself.")\n'
         '    digest = sha256(tmp)\n'),
    ],
    "capture.py": [
        ('''            if name.lower().endswith(HTML_EXT):
                kind = "page"
                try:
                    pdf, pdf_name = await _html_to_pdf(p, name, url, title)
                    p.unlink()
                    p = tmp / pdf_name
                    p.write_bytes(pdf)
                    name = pdf_name
                except (httpx.HTTPError, OSError) as e:
                    _say(f"{person} page print failed ({type(e).__name__}); filing the .html as it is")
''',
         '''            if name.lower().endswith(HTML_EXT + (".mht", ".mhtml", ".webarchive")):
                # 2026-12-20 (Jason): saved web pages are never kept, so no print to PDF either. Dropped here.
                kind = "page"
                p.unlink(missing_ok=True)
                _say(f"{person} saved page dropped (web pages are not kept)")
                continue
'''),
        ('''        results = await share.process(email, title, text, "" if files else url, files)''',
         '''        if kind == "page" and not files:   # only web pages came: say so, and do NOT print the link instead
            return _answer(request, {"ok": False, "message": "Saved web pages are not kept. Send a PDF or the file."}, 415)
        results = await share.process(email, title, text, "" if files else url, files)'''),
    ],
}
for rel, reps in EDITS.items():
    f = root / rel
    t = f.read_text(encoding="utf-8")
    for old, new in reps:
        n = t.count(old)
        assert n == 1, f"{rel}: expected 1 match, found {n}: {old[:70]!r}"
        t = t.replace(old, new)
    f.write_text(t, encoding="utf-8")
    print("patched", rel)
