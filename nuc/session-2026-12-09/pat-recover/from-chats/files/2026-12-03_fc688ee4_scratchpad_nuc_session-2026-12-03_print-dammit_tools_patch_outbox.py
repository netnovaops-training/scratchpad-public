"""patch_outbox.py (2026-12-03): archive everything Mom sends to Paperless (Jason: "everything my mom sends can be
archived to there"). pat keeps an outbox (DATA/outbox/<id>.<ext> + <id>.json) written the moment an item is ready,
so deleting it from her list never loses it. The NUC's pd_to_paperless.py pulls the outbox (GET /api/outbox,
GET /api/outbox/<id>), files each into Paperless, then acks (POST /api/outbox/done) and pat removes that copy."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "app.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('''def new_item(''', '''OUTBOX = DATA / "outbox"


def to_outbox(it, made=False):
    """Copy a ready item into the Paperless outbox (made = a page the skills made, not something she sent)."""
    f = FILES / f"{it['id']}.{it['ext']}"
    if not f.is_file():
        return
    OUTBOX.mkdir(parents=True, exist_ok=True)
    (OUTBOX / f.name).write_bytes(f.read_bytes())
    (OUTBOX / f"{it['id']}.json").write_text(json.dumps(
        {"id": it["id"], "ext": it["ext"], "name": it["name"], "by": it["by"], "added": it["added"],
         "made": made, "layout": it.get("skill", "")}))


def new_item(''')
# direct uploads (pdf/jpg/png) are ready at once
rep('''            (FILES / f"{it['id']}.{kind[0]}").write_bytes(body)
            add(it)''', '''            (FILES / f"{it['id']}.{kind[0]}").write_bytes(body)
            add(it)
            to_outbox(it)''')
# converted items: once the PDF exists
rep('''        if it:
            it.update(upd)
            save(q)''', '''        if it:
            it.update(upd)
            save(q)
    if it and upd.get("status") == "queued":
        to_outbox(it, made=job[0] == "nicer")''')
rep('''        if path == "/api/memories":''', '''        if path == "/api/outbox":   # Paperless archive (NUC): what is waiting
            rows = []
            for j in sorted(OUTBOX.glob("*.json")) if OUTBOX.is_dir() else []:
                try:
                    rows.append(json.loads(j.read_text()))
                except ValueError:
                    pass
            return self.send(200, rows)
        m = re.fullmatch(r"/api/outbox/([a-f0-9]{16})", path)
        if m:
            f = next(OUTBOX.glob(f"{m[1]}.*[!n]"), None) if OUTBOX.is_dir() else None
            if not f or f.suffix == ".json":
                return self.send(404, {"error": "gone"})
            return self.send(200, f.read_bytes(), "application/octet-stream")
        if path == "/api/memories":''')
rep('''        if path == "/api/feedback" and self.writable():''', '''        if path == "/api/outbox/done" and self.writable():   # NUC filed it in Paperless: drop the copy
            try:
                oid = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 512)))["id"]
            except (ValueError, KeyError, TypeError):
                return self.send(400, {"error": "bad json"})
            if not re.fullmatch(r"[a-f0-9]{16}", str(oid)):
                return self.send(400, {"error": "bad id"})
            for f in OUTBOX.glob(f"{oid}.*"):
                f.unlink(missing_ok=True)
            return self.send(200, {"ok": True})
        if path == "/api/feedback" and self.writable():''')
p.write_text(s, encoding="utf-8", newline="\n")
print("patched")
