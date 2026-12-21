#!/usr/bin/env python3
"""test_make_pdf.py - checks team-mcp make_pdf on the NUC (2026-12-04, P2-API-document-pdf-service-everything-gotenberg-pi).

Run on the NUC: python3 test_make_pdf.py /path/to/server.py
Makes small inputs under ~/sandbox/pdf-test/ (a ROOTS folder), converts md/html/csv/txt, and checks that a private
path, a secret-looking name, a bad extension and a path outside ROOTS are refused. Prints one line per case.
"""
import importlib.util
import pathlib
import sys

spec = importlib.util.spec_from_file_location("srv", sys.argv[1])
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

d = pathlib.Path.home() / "sandbox" / "pdf-test"
d.mkdir(parents=True, exist_ok=True)
files = {
    "a;b,c.md": "# Title\n\nSome *markdown*, a table:\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
    "page.html": "<!doctype html><h1>Hello</h1><p>html route</p>",
    "rows.csv": "a,b\n1,2\n",
    "note.txt": "plain text\n",
    "bad.exe": "x",
    "my-token.txt": "not really",
}
for n, body in files.items():
    (d / n).write_text(body, encoding="utf-8")

fails = 0


def case(label, fn, expect_ok):
    global fails
    try:
        r = fn()
        ok = expect_ok and r.startswith("PDF written: ")
        if ok:
            out = pathlib.Path(r.split("PDF written: ")[1].split(" (")[0])
            ok = out.read_bytes()[:5] == b"%PDF-"
        print(("PASS " if ok else "FAIL ") + label + ": " + r)
    except Exception as e:  # noqa: BLE001
        ok = not expect_ok
        print(("PASS " if ok else "FAIL ") + label + f": refused/raised {type(e).__name__}: {e}")
    fails += 0 if ok else 1


for n in ("a;b,c.md", "page.html", "rows.csv", "note.txt"):
    case("convert " + n, lambda n=n: srv.make_pdf(str(d / n)), True)
case("bad extension", lambda: srv.make_pdf(str(d / "bad.exe")), False)
case("secret-looking name", lambda: srv.make_pdf(str(d / "my-token.txt")), False)
case("outside ROOTS", lambda: srv.make_pdf("/etc/hostname"), False)
case("private root", lambda: srv.make_pdf(str(pathlib.Path.home() / "money-autopilot" / "x.md")), False)
case("traversal", lambda: srv.make_pdf(str(d / ".." / ".." / ".ssh" / "config")), False)
print("fails:", fails)
sys.exit(1 if fails else 0)
