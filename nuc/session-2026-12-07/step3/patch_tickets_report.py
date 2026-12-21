"""Patch bin/tickets.py: `report` command + report data after `close` (TAGGING-DESIGN.md step 3a, 2026-12-07)."""
import pathlib
p = pathlib.Path("bin/tickets.py")
s = p.read_text()


def rep(a, b):
    """Replace exactly one occurrence of a with b, or stop."""
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep('''  tickets.py close NAME "evidence"        Verified + checklist ticked + closed/ + DONE-LOG line
''', '''  tickets.py close NAME "evidence"        Verified + checklist ticked + closed/ + DONE-LOG line, then the
                                          case-page report data (a failed report warns, never blocks the close)
  tickets.py report NAME                  (re)build tickets/report-data/NAME.json for the garden case page
''')
rep('''def main():''', '''def report(name):
    """Build NAME's case-page report data (report_data.py) after a close or on demand. Returns 0 or 1.

    Never raises and never undoes a close: a refused scan, a broken tag line, Docker down, anything, becomes one
    warning line on stderr. Messages from report_data name the ticket line, never a secret value.
    OUTCOME 2026-12-07: TAGGING-DESIGN.md step 3a; tested in test_tickets_report.py (pass, refuse and crash paths).
    """
    try:
        import report_data as rd
        rc = rd.main([name])
    except Exception as e:  # noqa: BLE001  the close already happened; report trouble must stay a warning
        print(f"warning: report data not built for {name}: {type(e).__name__}", file=sys.stderr)
        return 1
    if rc:
        print(f"warning: report data not built for {name} (reason above); rerun: tickets.py report {name}",
              file=sys.stderr)
    return 1 if rc else 0


def main():''')
rep('''    sub.add_parser("questions")
''', '''    sub.add_parser("questions")
    sub.add_parser("report").add_argument("name")
''')
rep('''            tl.close(o.name, o.evidence)
''', '''            tl.close(o.name, o.evidence)
            report(o.name)
''')
rep('''        elif o.cmd == "reopen":''', '''        elif o.cmd == "report":
            sys.exit(report(o.name))
        elif o.cmd == "reopen":''')
p.write_text(s)
print("patched")
