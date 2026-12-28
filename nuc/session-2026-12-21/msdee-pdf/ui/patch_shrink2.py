"""patch_shrink2.py (2026-12-21, Jason: "compress and ocr all PDFs coming in and all future pdfs ... complete and
repaired and readable but also compressed ... take as little unnecessary space as possible. Images may need to be in
monochrome"). New optimize() in pd_index.py:
  1. repair: qpdf rewrites a damaged file (rc 3 = repaired with warnings); if qpdf cannot, ghostscript re-writes it
  2. grey: ghostscript, DeviceGray, pictures down to 150 dpi (/ebook) -- the printer is black and white anyway
  3. ocrmypdf --skip-text --rotate-pages -O3 (lossless JBIG2 for black-and-white scans, pngquant) -- NOT lossy JBIG2,
     which can swap look-alike letters and numbers
  4. keep the smallest candidate that passes the checks: opens (qpdf --check), same page count, keeps >= 90 % of the
     text, >= 20 characters a page; else the OCR-only copy; else the original bytes.
Originals are never touched (Paperless keeps them, and orig.pdf stays next to opt.pdf).
--reshrink: redo every paper already in Find from its orig.pdf, refresh page pictures + page text (the folder
owner and details made by Hermes stay)."""
import pathlib

p = pathlib.Path("pd_index.py")
s = p.read_text()
start = s.index("def optimize(orig, opt):")
end = s.index("def thumbs(")
new = '''def optimize(orig, opt):
    """Repair -> grey 150 dpi -> OCR + lossless -O3; keep the smallest copy that passes every check (SHRINK2-12-21)."""
    work = opt.parent / "shrink.tmp"
    work.mkdir(exist_ok=True)
    try:
        fixed = work / "fixed.pdf"
        try:
            sh("qpdf", str(orig), str(fixed), ok=(0, 3))
        except Exception:  # noqa: BLE001 - qpdf gave up: let ghostscript rebuild it
            sh("nice", "-n", "15", "gs", "-q", "-o", str(fixed), "-sDEVICE=pdfwrite", str(orig), timeout=1800)
        n0, c0 = pages_of(fixed), chars_of(fixed)
        grey = work / "grey.pdf"
        try:
            sh("nice", "-n", "15", "gs", "-q", "-o", str(grey), "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook",
               "-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray", "-dAutoRotatePages=/None",
               str(fixed), timeout=1800)
        except Exception:  # noqa: BLE001 - keep colour if grey fails
            grey = fixed
        best = None
        for src, name in ((grey, "grey"), (fixed, "colour")):
            out = work / f"{name}-ocr.pdf"
            try:
                sh("nice", "-n", "15", "ocrmypdf", "--skip-text", "--rotate-pages", "--optimize", "3",
                   "--output-type", "pdf", "--jobs", "1", "-l", "eng", "-q", str(src), str(out), timeout=3600)
                sh("qpdf", "--check", str(out), ok=(0, 3))
                n1, c1 = pages_of(out), chars_of(out)
                if n1 != n0 or c1 < 0.9 * c0 or c1 < 20 * n1:
                    continue
                if best is None or out.stat().st_size < best.stat().st_size:
                    best = out
            except Exception:  # noqa: BLE001 - try the next candidate
                continue
            if best is not None and name == "grey":
                break               # grey passed: the colour copy can only be bigger
        if best is None:
            raise RuntimeError("no copy passed the checks")
        if best.stat().st_size >= orig.stat().st_size and chars_of(orig) >= 20 * n0:
            raise RuntimeError("no smaller and already readable")
        shutil.copyfile(best, opt)
        return "shrunk grey" if best.name.startswith("grey") else "shrunk"
    except Exception:  # noqa: BLE001 - any failure keeps the original bytes
        shutil.copyfile(orig, opt)
        return "original"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def page_text(c, did, opt):
    """Refresh page rows, search text and pattern details from opt.pdf (used by index_doc and --reshrink)."""
    n = pages_of(opt)
    c.execute("delete from pages where file_id=?", (did,))
    c.execute("delete from pages_fts where file_id=?", (did,))
    c.execute("delete from pages_tri where file_id=?", (did,))
    c.execute("delete from details where file_id=? and source='pattern'", (did,))
    for k in range(1, n + 1):
        t = sh("pdftotext", "-q", "-layout", "-f", str(k), "-l", str(k), str(opt), "-")
        c.execute("insert into pages values(?,?,?)", (did, k, len(t)))
        c.execute("insert into pages_fts(text, file_id, page) values(?,?,?)", (t, did, k))
        c.execute("insert into pages_tri(text, file_id, page) values(?,?,?)", (t, did, k))
        for kind, v in details(t):
            c.execute("insert or ignore into details(file_id, page, kind, value) values(?,?,?,?)", (did, k, kind, v))
    return n


def reshrink(c):
    """--reshrink: redo every paper from its orig.pdf with the new optimize(); 1 at a time, nice 15."""
    for orig in sorted(FILES.glob("*/orig.pdf"), key=lambda x: int(x.parent.name) if x.parent.name.isdigit() else 0):
        did = int(orig.parent.name)
        opt = orig.parent / "opt.pdf"
        before = opt.stat().st_size if opt.exists() else 0
        how = optimize(orig, opt)
        n = page_text(c, did, opt)
        thumbs(opt, orig.parent, n)
        c.execute("update files set pages=?, bytes_opt=?, status=? where id=?", (n, opt.stat().st_size, how, did))
        c.execute("delete from search_cache")
        c.commit()
        print(f"reshrink {did}: {before // 1024} KB -> {opt.stat().st_size // 1024} KB ({how})", flush=True)


'''
s = s[:start] + new + s[end:]
a = '''    n = pages_of(opt)
    thumbs(opt, folder, n)
    c.execute("delete from pages where file_id=?", (did,))
    c.execute("delete from pages_fts where file_id=?", (did,))
    c.execute("delete from pages_tri where file_id=?", (did,))
    c.execute("delete from details where file_id=? and source='pattern'", (did,))
    for k in range(1, n + 1):
        t = sh("pdftotext", "-q", "-layout", "-f", str(k), "-l", str(k), str(opt), "-")
        c.execute("insert into pages values(?,?,?)", (did, k, len(t)))
        c.execute("insert into pages_fts(text, file_id, page) values(?,?,?)", (t, did, k))
        c.execute("insert into pages_tri(text, file_id, page) values(?,?,?)", (t, did, k))
        for kind, v in details(t):
            c.execute("insert or ignore into details(file_id, page, kind, value) values(?,?,?,?)", (did, k, kind, v))
'''
assert s.count(a) == 1
s = s.replace(a, '''    n = page_text(c, did, opt)
    thumbs(opt, folder, n)
''')
a = '''    if "--rethumb" in sys.argv:'''
assert s.count(a) == 1
s = s.replace(a, '''    if "--reshrink" in sys.argv:
        return reshrink(c)
    if "--rethumb" in sys.argv:''')
s = s.replace("  3. shrink + OCR: ocrmypdf --skip-text -O2 --jobs 1 -> opt.pdf.",
              "  3. shrink + OCR (SHRINK2-12-21): repair, grey 150 dpi, ocrmypdf --skip-text -O3 lossless -> opt.pdf.")
p.write_text(s)
print("ok")
