# 12-22 Part 4 links -> picture: a shared link is fetched once, safely (linkfetch: public address only, pinned,
# redirects re-checked). Picture -> photo card; PDF -> as is; web page -> readable article (Novashare readable.py),
# or the walled-off browser print when the page has too little text.
p = "/home/user/print-dammit/app.py"
s = open(p, encoding="utf-8").read()
if "def from_link" in s:
    print("already"); raise SystemExit
a = "def convert(fid, job):\n"
assert s.count(a) == 1
s = s.replace(a, '''class LinkError(Exception):
    """A shared link that can't be printed; the message is shown on the card as is."""


def from_link(fid, url):
    """(pdf bytes or None, card updates) for a shared link. None = it was a picture, saved as FILES/<fid>.jpg|png."""
    import linkfetch
    import readable
    try:
        final, ctype, body = linkfetch.fetch(url)
    except ValueError as e:
        raise LinkError(str(e))
    kind = next((v for m, v in KINDS.items() if body.startswith(m)), None)
    if kind and kind[0] == "pdf":
        return body, {"source": final}
    if kind:   # a picture: it becomes a photo card (prints fit to the page)
        (FILES / f"{fid}.{kind[0]}").write_bytes(body)
        return None, {"ext": kind[0], "mime": kind[1], "size": len(body), "source": final}
    if "html" in ctype or body.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        title, text, n = readable.extract(body)
        if n >= 600:   # an article: only its words, no menus/ads/scripts
            page = readable.page_html(title, text, final).encode()
            return gotenberg("/forms/chromium/convert/html", [("index.html", page)], LETTER), {"source": final, "skill": "readable page"}
        return gotenberg("/forms/chromium/convert/url", fields={**LETTER, "url": final}), {"source": final}
    raise LinkError("That link isn't a page, a picture or a PDF.")


''' + a)
a = '''        elif job[0] == "url":
            pdf = gotenberg("/forms/chromium/convert/url", fields={**LETTER, "url": job[1]})
'''
assert s.count(a) == 1
s = s.replace(a, '''        elif job[0] == "url":
            pdf, extra = from_link(fid, job[1])
''')
a = '''        (FILES / f"{fid}.pdf").write_bytes(pdf)
        upd = {"status": "queued", "pages": pdf_pages(pdf), **extra}'''
assert s.count(a) == 1
s = s.replace(a, '''        if pdf is not None:
            (FILES / f"{fid}.pdf").write_bytes(pdf)
        upd = {"status": "queued", "pages": pdf_pages(pdf) if pdf is not None else 1, **extra}''')
a = '''        if job[0] != "nicer":
            msg = "Couldn't turn this into a PDF."'''
assert s.count(a) == 1
s = s.replace(a, '''        if isinstance(e, LinkError):
            msg = str(e)
        elif job[0] != "nicer":
            msg = "Couldn't turn this into a PDF."''')
open(p, "w", encoding="utf-8").write(s)
p = "/home/user/print-dammit/Dockerfile"
s = open(p, encoding="utf-8").read()
if " linkfetch.py " not in s:
    s = s.replace(" tidy.py /app/", " tidy.py linkfetch.py readable.py /app/")
    open(p, "w", encoding="utf-8").write(s)
print("ok")
