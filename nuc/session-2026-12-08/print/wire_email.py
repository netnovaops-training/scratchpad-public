"""12-08 batch 3, part 1/4: the closed-ticket email attaches the app-look Letter PDF (print_pdf); the Markdown PDF
(pdf_for) stays as the fallback. Run on the NUC in ~/learning-src."""
import pathlib
P = pathlib.Path("closed_pdf.py"); s = P.read_text()
NL = chr(10)
helper = NL.join([
    "def email_pdf(c):",
    '    """12-08: the app-look Letter PDF (print_pdf on the Pi); the Markdown PDF if the print maker fails."""',
    "    try:",
    "        import print_pdf",
    "        return print_pdf.make(int(c['id']))",
    "    except Exception as e:  # noqa: BLE001  fall back so the email still goes out",
    "        log(f\"print_pdf failed for {c['id']} ({type(e).__name__}); Markdown PDF instead\")",
    "        return pdf_for(c)",
    "", "", "def send(c, pdf):"])
assert s.count(NL + "def send(c, pdf):") == 1
s = s.replace("def send(c, pdf):", helper, 1)
n = s.count("pdf = pdf_for(c)") + s.count("send(c, pdf_for(c))")
assert n == 2, n
s = s.replace("pdf = pdf_for(c)", "pdf = email_pdf(c)").replace("send(c, pdf_for(c))", "send(c, email_pdf(c))")
P.write_text(s); print("closed_pdf.py wired")
