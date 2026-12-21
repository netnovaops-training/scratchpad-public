"""12-08 batch 3, part 1/4: route the ticket PDF, the share PDF and the closed-ticket email through print_pdf
(app look, Letter, made in the Pi's Chromium); closed_pdf's Markdown PDF stays as the fallback. Run on the NUC
in ~/learning-src; each edit asserts its anchor once, so a re-run or a changed file stops instead of guessing."""
import pathlib
P = pathlib.Path("tickets_app.py"); s = P.read_text()

HELPER = r'''

def make_pdf(tid, c, t, share=False):
    """12-08: the app-look Letter PDF (print_pdf, Pi Chromium); if that fails, the old Markdown PDF (closed_pdf)."""
    try:
        import print_pdf
        return print_pdf.make(tid, share=share)
    except Exception as e:  # noqa: BLE001  Pi print down: fall back, the PDF still gets made
        sys.stderr.write(f"print_pdf failed for {tid} ({type(e).__name__}); using the Markdown PDF\n")
    import closed_pdf
    import ticket_brief
    b = ticket_brief.get(str(tid), t) or {}
    return closed_pdf.pdf_for(dict(c, _brief=b.get("summary", "")), share=share)


def ticket_pdf(tid):'''
def once(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)

once("\n\ndef ticket_pdf(tid):", HELPER)
once("""    h = closed_pdf.fingerprint(t)   # 12-08: ticket file + Resolved note + PDF layout version (was the file only)""",
     """    import print_pdf
    h = closed_pdf.fingerprint(t) + print_pdf.version()[:6]   # 12-08: + print-maker assets, so a layout change rebuilds""")
once("""                import closed_pdf
                import ticket_brief
                b = ticket_brief.get(str(tid), t) or {}
                pdf = closed_pdf.pdf_for(dict(c, _brief=b.get("summary", "")))""",
     """                pdf = make_pdf(tid, c, t)""")
once("""        import closed_pdf
        import ticket_brief
        b = ticket_brief.get(str(tid), t) or {}
        pdf = closed_pdf.pdf_for(dict(c, _brief=b.get("summary", "")), share=True)""",
     """        pdf = make_pdf(tid, c, t, share=True)""")
P.write_text(s)
print("tickets_app.py wired")
