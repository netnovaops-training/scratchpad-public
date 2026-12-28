#!/usr/bin/env python3
"""va_to_paperless.py (2026-12-21, Jason: VA claim files "/jason searchable by casey and mom and hermes context").
Files every new file under /srv/va-claim (Drive copy + the two git repos) into msdee's Paperless, tagged
"folder:jason" + "VA claim", so the Print Dammit indexer puts them in JASON's folder: Mom and Casey see them only when
they tick "Jason's papers"; the Ask box (Hermes) reads them the same way.
- PDFs and pictures go as they are; Word files are turned into PDF by the local Gotenberg (127.0.0.1:3000);
  .md/.txt go as plain text. Everything else (code, json, .git) is skipped.
- Each file is sent once: sha256 list in /srv/va-claim/.uploaded (700 folder). A changed file = a new version.
- Token: ~/print-dammit/paperless-app.token (add + tag only, no delete), read at run time, never printed.
- Prints counts and file names only, never contents (these files hold an SSN and medical records).
Usage: va_to_paperless.py [--dry-run]
"""
import hashlib
import json
import sys
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path("/srv/va-claim")
DONE = ROOT / ".uploaded"
BASE, HOST = "http://127.0.0.1:8000/paperless", "msdee.example.com"
TOK = (Path.home() / "print-dammit/paperless-app.token").read_text().strip()
SEND = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".txt", ".md"}
SKIP = {"robots.txt", "claude.md", "agents.md", "license", "license.md"}   # repo plumbing, not claim papers
WORD = {".docx", ".doc", ".odt", ".rtf", ".xlsx", ".pptx"}
DRY = "--dry-run" in sys.argv


def call(path, data=None, ctype="application/json"):
    req = urllib.request.Request(BASE + path, data=data, headers={"Authorization": f"Token {TOK}", "Host": HOST,
                                 "Accept": "application/json", **({"Content-Type": ctype} if data else {})})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read() or b"null")


def tag_id(name):
    r = call("/api/tags/?name__iexact=" + urllib.request.quote(name))
    if r["results"]:
        return r["results"][0]["id"]
    return call("/api/tags/", json.dumps({"name": name, "matching_algorithm": 0}).encode())["id"]


def form(fields, fname, blob, mime):
    b = "va" + uuid.uuid4().hex
    out = b""
    for k, v in fields:
        out += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    out += (f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\n'
            f"Content-Type: {mime}\r\n\r\n").encode() + blob + f"\r\n--{b}--\r\n".encode()
    return out, f"multipart/form-data; boundary={b}"


def to_pdf(p):
    body, ct = form([], p.name, p.read_bytes(), "application/octet-stream")
    body = body.replace(b'name="document"', b'name="files"')
    req = urllib.request.Request("http://127.0.0.1:3000/forms/libreoffice/convert", data=body, headers={"Content-Type": ct})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def main():
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    files = [p for p in sorted(ROOT.rglob("*")) if p.is_file() and ".git" not in p.parts and not p.name.startswith(".")
             and p.suffix.lower() in SEND | WORD and p.name.lower() not in SKIP]
    tags = None if DRY else [tag_id("folder:jason"), tag_id("Jason"), tag_id("VA claim")]
    sent = skipped = failed = 0
    for p in files:
        blob = p.read_bytes()
        h = hashlib.sha256(blob).hexdigest()
        if h in done:
            skipped += 1
            continue
        rel = p.relative_to(ROOT)
        title = "VA claim: " + " / ".join(rel.parts[1:])[:120]
        if DRY:
            print("would send:", rel); sent += 1; continue
        try:
            ext = p.suffix.lower()
            if ext in WORD:
                blob, name, mime = to_pdf(p), p.stem + ".pdf", "application/pdf"
            elif ext in (".md", ".txt"):
                name, mime = p.stem + ".txt", "text/plain"
            else:
                name, mime = p.name, "application/octet-stream"
            body, ct = form([("title", title)] + [("tags", t) for t in tags], name, blob, mime)
            call("/api/documents/post_document/", body, ct)
            with DONE.open("a") as f:
                f.write(h + "\n")
            sent += 1
            time.sleep(2)   # let Paperless breathe on the Pi; printing wins
        except Exception as e:   # one bad file must not stop the rest; retried next run
            failed += 1
            print("failed:", rel, type(e).__name__, str(e)[:80])
    print(time.strftime("%F %T"), f"va_to_paperless: sent {sent}, already there {skipped}, failed {failed}")


if __name__ == "__main__":
    main()
