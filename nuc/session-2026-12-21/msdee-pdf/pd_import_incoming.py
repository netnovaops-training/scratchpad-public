#!/usr/bin/env python3
"""pd_import_incoming.py (2026-12-21, ticket 1413): load PDFs from /mnt/pat-usb/papers/incoming/ into Mom's own
Paperless on pat, keeping title, created date and tags from the sidecar <id>.json (made by mom_export.py on the NUC).

Uses the least-privilege app token (~/print-dammit/paperless-app.token, 600; user printdammit-app: view/add/change
documents, view/add tags). Missing tags are created by name. A file that was uploaded already (same sha256 noted in
incoming/.imported) is skipped, so re-runs are safe. Paperless itself refuses exact duplicates too.
The PDF stays in incoming/ (it is Mom's copy on her drive); Paperless keeps its own copy under paperless/media.
Usage: python3 pd_import_incoming.py [--dry-run]      Status: written + run 2026-12-21 (see README log).
"""
import json
import sys
import urllib.request
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8000/paperless"
HOST = "msdee.example.com"       # Paperless only answers its allowed hosts
INC = Path("/mnt/pat-usb/papers/incoming")
DONE = INC / ".imported"
TOK = (Path.home() / "print-dammit" / "paperless-app.token").read_text().strip()
DRY = "--dry-run" in sys.argv


def api(path, data=None, ctype="application/json"):
    h = {"Authorization": f"Token {TOK}", "Host": HOST, "Accept": "application/json"}
    if data is not None:
        h["Content-Type"] = ctype
    with urllib.request.urlopen(urllib.request.Request(BASE + path, data, h), timeout=120) as r:
        body = r.read().decode() or "{}"
    try:
        return json.loads(body)
    except ValueError:
        return body.strip().strip('"')


def tag_ids(names, cache):
    out = []
    for n in names:
        if n not in cache:
            r = api("/api/tags/?name__iexact=" + urllib.request.quote(n))
            cache[n] = r["results"][0]["id"] if r.get("count") else \
                api("/api/tags/", json.dumps({"name": n}).encode())["id"]
        out.append(cache[n])
    return out


def main():
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    cache, sent = {}, 0
    for side in sorted(INC.glob("*.json")):
        meta = json.loads(side.read_text())
        pdf = side.with_suffix(".pdf")
        if meta["sha256"] in done or not pdf.exists():
            continue
        if DRY:
            sent += 1
            continue
        b = uuid.uuid4().hex
        fields = {"title": meta.get("title") or pdf.stem}
        if meta.get("created"):
            fields["created"] = meta["created"][:10]
        parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
        parts += [f'--{b}\r\nContent-Disposition: form-data; name="tags"\r\n\r\n{t}\r\n'.encode()
                  for t in tag_ids(meta.get("tags") or [], cache)]
        name = meta.get("original_file_name") or pdf.name
        parts.append((f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{name}"\r\n'
                      "Content-Type: application/pdf\r\n\r\n").encode() + pdf.read_bytes() + b"\r\n")
        parts.append(f"--{b}--\r\n".encode())
        api("/api/documents/post_document/", b"".join(parts), f"multipart/form-data; boundary={b}")
        with DONE.open("a") as f:
            f.write(meta["sha256"] + "\n")
        sent += 1
    print(f"{'would send' if DRY else 'sent'}: {sent}  tags used: {len(cache)}")


if __name__ == "__main__":
    main()
