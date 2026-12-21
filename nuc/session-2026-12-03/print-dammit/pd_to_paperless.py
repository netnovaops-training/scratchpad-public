#!/usr/bin/env python3
"""pd_to_paperless.py (2026-12-03): file everything sent to Print Dammit into Paperless. NUC cron, every 30 min.

Jason 12-03: "everything my mom sends can be archived to there".
Pulls pat's outbox (GET http://100.64.0.16:8790/api/outbox; the NUC is the only address pat trusts), uploads each
file to Paperless, then acks it (POST /api/outbox/done) so pat drops its copy. A failed upload is NOT acked, so it
is retried next run.
Title "<Person>: <file name> (<YYYY-MM-DD>)". Tags: the person ("Mom" / "Jason"), "<Person>'s Print Dammit",
"Made by Print Dammit" for pages the skills made (as opposed to what she sent), and the type ("Mom's VA papers",
"Mom's receipts", "Mom's job papers", "Mom's flyers", "Mom's other papers"; read by the PC model on pat, none if
the PC was off). Items still being typed wait up to 15 min.
Paperless: http://localhost:8000/paperless (the proxy is loopback-only since T1115; the Host must be localhost),
with paperless_load's least-privilege hermes-docs token (view + add, no delete), read at run time, never printed.
Usage: python3 pd_to_paperless.py [--dry-run]       Status: written + tested 2026-12-03.
"""
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

os.environ.setdefault("PAPERLESS_BASE", "http://localhost:8000/paperless")
sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402

PAT = "http://100.64.0.16:8790"
H = {"X-Auth-Email": "user1@example.com", "X-Requested-With": "printdammit"}
KIND_TAG = {"va": "VA papers", "receipt": "receipts", "job": "job papers", "flyer": "flyers",
            "other": "other papers"}
MIME = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png"}


def pat(path, body=None):
    """GET (or POST JSON) one pat path; bytes back."""
    req = urllib.request.Request(PAT + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={**H, **({"Content-Type": "application/json"} if body is not None else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def upload(tok, title, fname, data, mime, tag_ids):
    """Paperless post_document (multipart: title, tags, document)."""
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="title"\r\n\r\n{title}\r\n'.encode()]
    parts += [f'--{b}\r\nContent-Disposition: form-data; name="tags"\r\n\r\n{t}\r\n'.encode() for t in tag_ids]
    parts.append((f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\n'
                  f"Content-Type: {mime}\r\n\r\n").encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    pl.api(tok, "/api/documents/post_document/", b"".join(parts), f"multipart/form-data; boundary={b}")


def main():
    dry = "--dry-run" in sys.argv
    items = json.loads(pat("/api/outbox"))
    if not items:
        return print(f"{time.strftime('%F %R')} nothing to file")
    tok = None if dry else pl.token()
    tags, done = {}, 0
    for it in items:
        if it.get("classifying") and time.time() - it["added"] < 900:   # type tag still being worked out
            continue
        person = it.get("by") if it.get("by") in ("Mom", "Jason") else "Mom"
        day = time.strftime("%Y-%m-%d", time.localtime(it["added"]))
        title = f"{person}: {it['name']} ({day})"[:120]
        names = [person, f"{person}'s Print Dammit"] + (["Made by Print Dammit"] if it.get("made") else [])
        if it.get("kind") in KIND_TAG:   # type tag (Jason 12-03: "and tagged")
            names.append(f"{person}'s {KIND_TAG[it['kind']]}")
        if dry:
            print("would file:", title, names)
            continue
        try:
            for n in names:
                if n not in tags:
                    tags[n] = pl.ensure_tag(tok, n)
            data = pat(f"/api/outbox/{it['id']}")
            ext = it["ext"] if it["ext"] in MIME else "pdf"
            upload(tok, title, f"{it['id']}.{ext}", data, MIME[ext], [tags[n] for n in names])
            pat("/api/outbox/done", {"id": it["id"]})
            done += 1
        except Exception as e:  # noqa: BLE001 -- leave it in the outbox; next run retries
            print(f"failed {it['id']}: {type(e).__name__}: {str(e)[:150]}")
    print(f"{time.strftime('%F %R')} filed {done} of {len(items)}")


if __name__ == "__main__":
    main()
