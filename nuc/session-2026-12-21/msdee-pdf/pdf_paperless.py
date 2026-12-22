"""1412 stage 2: shrink the NUC Paperless documents by re-import (12-21; Jason: keep tags + owner, history can go,
old doc deleted automatically once the new one passes the checks).

Host side (stdlib + ~/paperless_load.py / ~/paperless_people.py; admin token from Pass, never printed). Two steps, the
shrinking itself is the normal pdf_shrink.py run (same hybrid engine, same 4 checks) in between:
  fetch [--limit N]  download originals of PDF docs not seen yet -> ~/shrink/pl-in/<docid>.pdf + .json (metadata),
                     queue them in state.db items (source='paperless'). Mom's docs on this Paperless are included.
  swap               every paperless item pdf_shrink marked 'shrunk':
                     1 upload the staged copy (post_document: title, created, correspondent, type, tags) -> task id
                     2 wait for the task; new doc id
                     3 copy owner + permissions + custom fields + notes; move the ASN (clear on old, set on new)
                     4 re-read the new doc: tags/correspondent/type/owner/created/page count must equal the old
                     5 only then DELETE the old doc (goes to Paperless's trash, which keeps it for a while)
                     Any step fails -> new doc deleted if it was made, old doc untouched, item status 'failed'.
                     no_gain / failed items: old doc stays as it is.
  report             counts + GB saved.
Idempotent: a doc id already in pl-in or state.db is skipped; swap only touches status 'shrunk' paperless rows and
marks 'swapping' first. The review page ignores source='paperless'.
"""
import json
import sqlite3
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402
import paperless_people as people  # noqa: E402

HOME = Path("/home/user")
IN = HOME / "shrink" / "pl-in"
DB = HOME / "shrink" / "state.db"
KEEP = ("title", "created", "correspondent", "document_type", "tags", "owner", "archive_serial_number",
        "custom_fields", "page_count", "notes", "permissions")


def db():
    """state.db with WAL (pdf_shrink.py may be running)."""
    c = sqlite3.connect(DB, timeout=60)
    c.execute("pragma journal_mode=wal")
    return c


def raw(tok, path, method="GET"):
    """Bytes from the API (downloads)."""
    import urllib.request
    req = urllib.request.Request(pl.BASE + path, headers={"Authorization": f"Token {tok}"}, method=method)
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def cmd_fetch(limit):
    """Download originals + metadata for PDF docs not yet queued."""
    import hashlib
    tok = people.admin_token()
    IN.mkdir(parents=True, exist_ok=True)
    c = db()
    seen = {int(p.stem) for p in IN.glob("*.json")}
    n, page = 0, 1
    while n < limit:
        r = pl.api(tok, f"/api/documents/?page={page}&page_size=100&ordering=id&full_perms=true"
                        f"&mime_type=application/pdf")
        for d in r.get("results", []):
            if n >= limit:
                break
            if d["id"] in seen or d.get("mime_type") != "application/pdf":
                continue
            b = raw(tok, f"/api/documents/{d['id']}/download/?original=true")
            if not b.startswith(b"%PDF"):
                continue
            f = IN / f"{d['id']}.pdf"
            f.write_bytes(b)
            (IN / f"{d['id']}.json").write_text(json.dumps({k: d.get(k) for k in KEEP}))
            sha = hashlib.sha256(b).hexdigest()
            c.execute("insert or ignore into items(sha, path, source, bytes_in) values (?,?,?,?)",
                      (sha, str(f), "paperless", len(b)))
            c.commit()
            n += 1
        if not r.get("next"):
            break
        page += 1
    print(f"fetched {n}")


def post_document(tok, meta, pdf):
    """Upload; returns the consume task id."""
    bnd = uuid.uuid4().hex
    parts = []

    def field(k, v):
        parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    field("title", meta["title"])
    if meta.get("created"):
        field("created", meta["created"])
    for k in ("correspondent", "document_type"):
        if meta.get(k):
            field(k, str(meta[k]))
    for t in meta.get("tags") or []:
        field("tags", str(t))
    fname = (meta["title"].replace("/", "_").replace('"', "")[:150] or "document") + ".pdf"
    parts.append(f'--{bnd}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\n'
                 f"Content-Type: application/pdf\r\n\r\n".encode() + pdf + b"\r\n")
    parts.append(f"--{bnd}--\r\n".encode())
    r = pl.api(tok, "/api/documents/post_document/", b"".join(parts), f"multipart/form-data; boundary={bnd}")
    return (r.get("raw") or "").strip().strip('"') or r.get("task_id", "")


def wait_task(tok, task):
    """New document id, or raise with Paperless's reason."""
    for _ in range(240):   # up to 20 min (big scans OCR slowly)
        t = pl.api(tok, f"/api/tasks/?task_id={task}")
        t = t[0] if isinstance(t, list) and t else (t.get("results") or [{}])[0] if isinstance(t, dict) else {}
        if t.get("status") == "SUCCESS" and t.get("related_document"):
            return int(t["related_document"])
        if t.get("status") == "FAILURE":
            raise RuntimeError(f"consume failed: {str(t.get('result'))[:150]}")
        time.sleep(5)
    raise RuntimeError("consume timed out")


def same(old, new):
    """List of fields that differ (empty = good)."""
    bad = [k for k in ("correspondent", "document_type", "owner", "page_count") if old.get(k) != new.get(k)]
    if sorted(old.get("tags") or []) != sorted(new.get("tags") or []):
        bad.append("tags")
    if (old.get("created") or "")[:10] != (new.get("created") or "")[:10]:
        bad.append("created")
    if (old.get("archive_serial_number") or None) != (new.get("archive_serial_number") or None):
        bad.append("asn")
    return bad


def swap_one(tok, docid, staged):
    """Steps 1-5 for one doc; returns bytes of the new original."""
    meta = json.loads((IN / f"{docid}.json").read_text())
    live = pl.api(tok, f"/api/documents/{docid}/?full_perms=true")   # tags etc. may have changed since fetch
    meta.update({k: live.get(k) for k in KEEP if k in live})
    pdf = Path(staged).read_bytes()
    new = None
    try:
        new = wait_task(tok, post_document(tok, meta, pdf))
        asn = meta.get("archive_serial_number")
        if asn:
            pl.api(tok, f"/api/documents/{docid}/", json.dumps({"archive_serial_number": None}).encode(),
                   "application/json", "PATCH")
        perms = meta.get("permissions") or {}
        patch = {"owner": meta.get("owner"), "archive_serial_number": asn,
                 "custom_fields": [{"field": f["field"], "value": f["value"]} for f in meta.get("custom_fields") or []],
                 "set_permissions": {a: {"users": (perms.get(a) or {}).get("users", []),
                                         "groups": (perms.get(a) or {}).get("groups", [])} for a in ("view", "change")}}
        pl.api(tok, f"/api/documents/{new}/", json.dumps(patch).encode(), "application/json", "PATCH")
        for note in meta.get("notes") or []:
            pl.api(tok, f"/api/documents/{new}/notes/", json.dumps({"note": note.get("note", "")}).encode(),
                   "application/json", "POST")
        got = pl.api(tok, f"/api/documents/{new}/?full_perms=true")
        bad = same(meta, got)
        if bad:
            raise RuntimeError(f"new doc differs: {bad}")
        pl.api(tok, f"/api/documents/{docid}/", method="DELETE")
        return new
    except Exception:
        if new:
            pl.api(tok, f"/api/documents/{new}/", method="DELETE")
        if meta.get("archive_serial_number"):   # put the ASN back on the old doc if we moved it
            try:
                pl.api(tok, f"/api/documents/{docid}/",
                       json.dumps({"archive_serial_number": meta["archive_serial_number"]}).encode(),
                       "application/json", "PATCH")
            except RuntimeError:
                pass
        raise


def cmd_swap():
    """Swap every shrunk paperless item."""
    tok = people.admin_token()
    c = db()
    rows = c.execute("select sha, path, staged from items where source='paperless' and status='shrunk'").fetchall()
    ok = fail = 0
    for sha, path, staged in rows:
        if c.execute("update items set status='swapping' where sha=? and status='shrunk'", (sha,)).rowcount != 1:
            continue
        c.commit()
        docid = int(Path(path).stem)
        try:
            new = swap_one(tok, docid, staged)
            Path(staged).unlink(missing_ok=True)
            Path(path).unlink(missing_ok=True)   # our downloaded copy of the old original (Paperless trash has it)
            c.execute("update items set status='done', staged=?, updated=datetime('now') where sha=?",
                      (f"paperless:{docid}->{new}", sha))
            ok += 1
            print(f"done {docid} -> {new}")
        except Exception as e:   # noqa: BLE001  one bad doc must not stop the batch
            c.execute("update items set status='failed', error=?, updated=datetime('now') where sha=?",
                      (str(e)[:300], sha))
            fail += 1
            print(f"failed {docid}: {str(e)[:150]}")
        c.commit()
    print(f"swap: {ok} done, {fail} failed")


def cmd_report():
    """Counts and GB saved for the paperless rows."""
    c = db()
    for r in c.execute("select status, count(*), round(sum(bytes_in-coalesce(bytes_out,bytes_in))/1e9,3) "
                       "from items where source='paperless' group by 1"):
        print(*r)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["fetch"]:
        cmd_fetch(int(a[a.index("--limit") + 1]) if "--limit" in a else 300)
    elif a[:1] == ["swap"]:
        cmd_swap()
    else:
        cmd_report()
