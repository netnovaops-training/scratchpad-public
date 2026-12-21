"""patch_refile.py - P2-UI-one-ticket-app-beta parts 15+16 (2026-12-09): Paperless gets the app-look PDF with pictures.

Jason 12-09: "replace all the PDFs with those that have it and do it in the future"; answer: replace in Paperless,
no new emails. closed_to_paperless already swaps a ticket's copy when its fingerprint changes (old copy -> Paperless
trash, restorable). Changes: it files the app-look PDF (print_pdf, evidence card + pictures; WAS the Markdown PDF),
the fingerprint now also covers the ticket's picture files (a new aimed shot re-files it), and PDF_VERSION moves so
all 221 are re-filed by the hourly cron (batch 20 per run). Emails are not re-sent (closed_pdf state untouched).
Run on the NUC: python3 patch_refile.py (backups *.bak-refile-20261209).
"""
import pathlib
import shutil

D = pathlib.Path.home() / "learning-src"


def edit(name, pairs):
    p = D / name
    shutil.copy2(p, p.with_name(p.name + ".bak-refile-20261209"))
    s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:70])
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", name)


edit("closed_pdf.py", [
    ('PDF_VERSION = "2026-12-08 trophy+resolved"',
     'PDF_VERSION = "2026-12-09 app look + evidence card + start/close pictures"   # WAS "2026-12-08 trophy+resolved"'),
    (r'''    return hashlib.sha256((PDF_VERSION + "\0" + t["text"] + "\0" + json.dumps(_resolved(t), sort_keys=True))
                          .encode()).hexdigest()[:12]''',
     r'''    d = SNAPDIR / str(t["fields"].get("ID", "_none"))   # 12-09: a new picture of the ticket re-files it too
    pics = sorted(p.name for p in d.glob("*.jpg")) if d.is_dir() else []
    return hashlib.sha256((PDF_VERSION + "\0" + t["text"] + "\0" + json.dumps(_resolved(t), sort_keys=True)
                           + "\0" + "|".join(pics)).encode()).hexdigest()[:12]'''),
])
edit("closed_to_paperless.py", [
    ('''            pdf = cp.pdf_for(c)   # build first''',
     '''            pdf = cp.email_pdf(c)   # 12-09: app look with evidence card + pictures (WAS cp.pdf_for, Markdown). Build first'''),
])
