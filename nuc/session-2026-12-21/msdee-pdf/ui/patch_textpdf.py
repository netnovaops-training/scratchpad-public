"""patch_textpdf.py (2026-12-21): Paperless keeps .txt/.md as text (no PDF version), so the indexer failed on them
("May not be a PDF"). Now a non-PDF download that is text is laid out as a plain readable page by the local Gotenberg
(127.0.0.1:3000, host network) and indexed like any PDF. Anything else that is not a PDF still fails (and is retried)."""
import pathlib
p = pathlib.Path("pd_index.py")
s = p.read_text()
a = '''raw=True))
    how = optimize(orig, opt)'''
b = '''raw=True))
    if orig.read_bytes()[:5] != b"%PDF-" and (d.get("mime_type") or "").startswith("text/"):   # TEXTPDF-12-21
        text_to_pdf(orig, d.get("title") or "")
    how = optimize(orig, opt)'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''def index_doc(c, d):'''
b = '''def text_to_pdf(path, title):
    """A text/markdown paper -> a simple, readable PDF (Gotenberg Chromium), written over path."""
    import html
    import uuid
    body = path.read_bytes().decode("utf-8", "replace")
    page = (f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>body{{font:12pt/1.4 "
            f"sans-serif;margin:0}}h1{{font-size:15pt}}pre{{white-space:pre-wrap;font:11pt/1.4 monospace}}</style>"
            f"<h1>{html.escape(title)}</h1><pre>{html.escape(body)}</pre>").encode()
    b = "pd" + uuid.uuid4().hex
    form = (f'--{b}\\r\\nContent-Disposition: form-data; name="files"; filename="index.html"\\r\\n'
            f"Content-Type: text/html\\r\\n\\r\\n").encode() + page + f"\\r\\n--{b}--\\r\\n".encode()
    req = urllib.request.Request("http://127.0.0.1:3000/forms/chromium/convert/html", data=form,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        path.write_bytes(r.read())


def index_doc(c, d):'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_text(s)
print("ok")
