"""patch_share_api.py - part 4/5 (2026-12-08): the owner-side share API in ~/learning-src.
  POST api/ticket/<No.>/share   -> 200 {url, id, expires}   (frozen share-mode PDF, 7 days; share_links.create)
  POST api/ticket/<No.>/unshare {id} -> 200 {stopped: true} | 404
  GET  api/ticket/<No.>/shares  -> 200 [{id, created, expires}]
Edits beta_preview.py (_POST regex, handlers, handle_get) and todo_api.py (_APP_GET / _APP_POST). Idempotent:
refuses to run twice. Run on the NUC: python3 patch_share_api.py  (backups taken first by hand)."""
import pathlib
import sys

D = pathlib.Path.home() / "learning-src"
bp, ta = D / "beta_preview.py", D / "todo_api.py"
B, T = bp.read_text(), ta.read_text()
if "def _share(" in B:
    sys.exit("already patched")


def sub(s, old, new):
    if s.count(old) != 1:
        sys.exit(f"anchor not found once: {old[:60]!r}")
    return s.replace(old, new)


B = sub(B, "(answer|note|ask|rejudge|restore)\")   # 12-08: + trophy re-judge",
        "(answer|note|ask|rejudge|restore|share|unshare)\")   # 12-08: + trophy re-judge, share links")
B = sub(B, "def _note(tid, body):", '''def _share(tid, body):
    """Part 4/5 (12-08, Jason: "Expiring link"): a frozen 7-day public copy of the PDF without "Your notes" and
    "Asked Hermes" (closed_pdf share mode). The token is in the returned url only; the store keeps its hash."""
    c, t = _ticket(tid)
    if not c:
        return NOT_FOUND
    try:
        import closed_pdf
        import ticket_brief
        b = ticket_brief.get(str(tid), t) or {}
        pdf = closed_pdf.pdf_for(dict(c, _brief=b.get("summary", "")), share=True)
    except Exception as e:  # noqa: BLE001  Pi down / render failed
        return 502, json.dumps({"error": "could not make the PDF", "why": type(e).__name__}), "application/json"
    import share_links
    return 200, json.dumps(share_links.create(tid, pdf)), "application/json"


def _unshare(tid, body):
    """Stop one share link early ({"id": 12 hex chars from /shares}); its file goes to the trash."""
    import share_links
    if share_links.revoke(tid, str(body.get("id") or "")):
        return 200, json.dumps({"stopped": True}), "application/json"
    return _err(404, "no live link with that id on this ticket")


def _note(tid, body):''')
B = sub(B, '''"rejudge": _rejudge,
            "restore": _restore}''', '''"rejudge": _rejudge,
            "restore": _restore, "share": _share, "unshare": _unshare}''')
B = sub(B, '''    m = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})(/pdf)?", path)''',
        '''    ms = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})/shares", path)
    if ms:   # part 4/5: live share links (no tokens: only hashes are stored)
        import share_links
        return 200, json.dumps(share_links.active(int(ms.group(1)))), "application/json"
    m = re.fullmatch(r"/beta/api/ticket/(\\d{1,6})(/pdf)?", path)''')
T = sub(T, "(?:/pdf|/asks)?|api/shot", "(?:/pdf|/asks|/shares)?|api/shot")
T = sub(T, "answer|note|ask|rejudge|restore|share)|new)", "answer|note|ask|rejudge|restore|share|unshare)|new)")
bp.write_text(B)
ta.write_text(T)
print("patched")
