"""patch_consume_owner.py (2026-12-21, Jason: "compress and ocr all PDFs coming in and all future pdfs").
Found: app.to_outbox dropped every sent PDF into msdee Paperless /consume with NO owner, so Jason's and Casey's papers
landed in Mom's folder, and photos were never filed. Now: PDFs AND photos go to /consume/folder:<who>/ (Mom = root);
Paperless turns sub-folders into tags (CONSUMER_RECURSIVE + SUBDIRS_AS_TAGS), OCRs them, and the indexer makes the
small OCR'd copy (ocrmypdf -O2) that Find shows. Backups: ~/archive-pd/2026-12-21/*.before-consume."""
import pathlib


def edit(fn, a, b):
    p = pathlib.Path(fn)
    s = p.read_text()
    assert s.count(a) == 1, (fn, a[:50])
    p.write_text(s.replace(a, b))


edit("app.py", '''    if it["ext"] == "pdf" and consume.is_dir():
        safe = re.sub(r"[^\\w .()-]", "", it["name"])[:80] or it["id"]
        (consume / f"{safe.removesuffix('.pdf')}-{it['id'][:6]}.pdf").write_bytes(f.read_bytes())''',
     '''    if it["ext"] in ("pdf", "jpg", "jpeg", "png") and consume.is_dir():   # 12-21: photos too, into the sender's folder
        sub = {"Jason": "folder:jason", "Zanetta": "folder:zanetta"}.get(it.get("by"), "")
        dest = consume / sub if sub else consume
        dest.mkdir(exist_ok=True)
        safe = re.sub(r"[^\\w .()-]", "", it["name"])[:80] or it["id"]
        stem = re.sub(r"\\.(pdf|jpe?g|png)$", "", safe, flags=re.I)
        (dest / f"{stem}-{it['id'][:6]}.{it['ext']}").write_bytes(f.read_bytes())''')
edit("compose.yml", '''      PAPERLESS_CONSUMER_POLLING: "60"''',
     '''      PAPERLESS_CONSUMER_POLLING: "60"
      PAPERLESS_CONSUMER_RECURSIVE: "true"        # 12-21: /consume/folder:jason/x.pdf -> tag folder:jason
      PAPERLESS_CONSUMER_SUBDIRS_AS_TAGS: "true"''')
print("ok")
