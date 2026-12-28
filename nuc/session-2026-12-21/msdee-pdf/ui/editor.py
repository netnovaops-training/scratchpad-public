"""Fix the words (12-21 AFK, plan G4; Jason: "edit the PDFs into a usable document ... simply edit the text and parse
it out for her, in the browser, then save it to PDF to reprint").

  GET  /api/paper/<id>/text            -> {title, blocks:[{t:"h"|"p", text}]} from the indexed page text
  POST /api/paper/<id>/edit {title, blocks}  (CSRF checked in app.py)
       -> a clean new PDF (Gotenberg, Letter, greyscale-safe) added to the print list as "<title> (fixed)".
The original paper is never changed: Undo = just use the original. Who may edit = who may open (find.may_open).
Text is escaped before it goes into the HTML; blocks and sizes are capped.
"""
import html
import re
import time

import find

MAX_BLOCKS, MAX_CHARS = 400, 120_000
CSS = """@page{size:Letter;margin:0.7in}
body{font:13pt/1.55 Georgia,'DejaVu Serif',serif;color:#111}
h1{font:700 22pt/1.2 'DejaVu Sans',Arial,sans-serif;margin:0 0 14pt;border-bottom:2pt solid #111;padding-bottom:6pt}
h2{font:700 15pt/1.3 'DejaVu Sans',Arial,sans-serif;margin:16pt 0 6pt;background:#e8e8e8;padding:4pt 8pt}
p{margin:0 0 9pt;white-space:pre-wrap}
footer{margin-top:22pt;font:9pt Arial,sans-serif;color:#555}"""


def blocks_of(text):
    """Split pdftotext output into headings and paragraphs (a short line on its own = heading)."""
    out = []
    for chunk in re.split(r"\n\s*\n", text):
        lines = [re.sub(r"\s{3,}", "   ", ln).strip() for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        joined = "\n".join(lines)
        head = len(lines) == 1 and len(joined) <= 60 and not joined.endswith((".", ",", ";"))
        out.append({"t": "h" if head else "p", "text": joined})
    return out


def get(h, path, email):
    m = re.fullmatch(r"/api/paper/(\d{1,7})/text", path)
    if not m:
        return False
    fid = int(m[1])
    c = find.db()
    if not find.may_open(c, fid, email):
        h.send(404, {"error": "gone"})
        return True
    f = c.execute("select title from files where id=?", (fid,)).fetchone()
    pages = c.execute("select text, page from pages_fts where file_id=? order by page", (fid,)).fetchall()
    blocks = []
    for p in sorted(pages, key=lambda r: int(r["page"])):
        blocks += blocks_of(p["text"] or "")
    h.send(200, {"title": (f["title"] if f else "") or "My paper", "blocks": blocks[:MAX_BLOCKS]})
    return True


def post(h, path, body, email, app):
    m = re.fullmatch(r"/api/paper/(\d{1,7})/edit", path)
    if not m:
        return False
    fid = int(m[1])
    if not find.may_open(find.db(), fid, email):
        h.send(404, {"error": "gone"})
        return True
    blocks = body.get("blocks")
    title = re.sub(r"\s+", " ", str(body.get("title") or "My paper")).strip()[:120] or "My paper"
    if not isinstance(blocks, list) or not blocks or len(blocks) > MAX_BLOCKS:
        h.send(400, {"error": "Nothing to save."})
        return True
    parts, total = [f"<h1>{html.escape(title)}</h1>"], 0
    for b in blocks:
        if not isinstance(b, dict):
            continue
        t = str(b.get("text") or "").strip()
        total += len(t)
        if not t:
            continue
        parts.append(f"<h2>{html.escape(t)}</h2>" if b.get("t") == "h" else f"<p>{html.escape(t)}</p>")
    if total > MAX_CHARS:
        h.send(413, {"error": "That is too much text for one paper."})
        return True
    page = (f"<!doctype html><meta charset=utf-8><style>{CSS}</style>" + "".join(parts) +
            f"<footer>Fixed copy made {time.strftime('%b %d, %Y')} with Print Dammit. The original is unchanged.</footer>")
    try:
        pdf = app.gotenberg("/forms/chromium/convert/html", [("index.html", page.encode())], app.LETTER)
    except Exception:  # noqa: BLE001  PDF maker down: say so plainly, nothing half-saved
        h.send(503, {"error": "The PDF maker isn't answering. Try again in a minute."})
        return True
    it = app.new_item(email, f"{title} (fixed)", "pdf", "application/pdf", len(pdf), pages=app.pdf_pages(pdf))
    app.FILES.mkdir(parents=True, exist_ok=True)
    (app.FILES / f"{it['id']}.pdf").write_bytes(pdf)
    app.add(it)
    h.send(200, it)
    return True
