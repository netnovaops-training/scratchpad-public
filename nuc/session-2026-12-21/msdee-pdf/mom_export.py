#!/usr/bin/env python3
"""mom_export.py (2026-12-21, ticket 1413 part 4): copy Mom's PDFs out of the NUC Paperless for her USB drive.

Finds every Paperless document that is Mom's: a tag whose name starts with "Mom" (e.g. "Mom", "Mom's VA papers",
"Mom's Print Dammit") or owned by a Paperless user whose name/email looks like Mom's. Downloads each ORIGINAL
(not the archive copy) plus a sidecar <id>.json with title, created date, tags (names), correspondent, type, owner.
Writes to ~/sandbox/mom-export/ (dedup by sha256); an rsync to msdee:/mnt/pat-usb/papers/ follows by hand.
Read-only on Paperless (GET only). Uses the admin token from paperless_people.admin_token() (Pass, never printed).
Usage: python3 mom_export.py [--dry-run]      Outcome: counts printed; verified 12-21 (see README log).
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402  (BASE, api())
import paperless_people as people  # noqa: E402  (admin_token())

OUT = Path.home() / "sandbox" / "mom-export"
DRY = "--dry-run" in sys.argv


def all_pages(tok, path):
    """Follow Paperless pagination ('next') and yield every result."""
    while path:
        d = pl.api(tok, path)
        yield from d.get("results", [])
        nxt = d.get("next")
        path = nxt.split("/api", 1)[1] if nxt else None
        path = ("/api" + path) if path else None


def main():
    tok = people.admin_token()
    tags = {t["id"]: t["name"] for t in all_pages(tok, "/api/tags/?page_size=500")}
    mom_tags = {i for i, n in tags.items() if n.lower().startswith("mom")}
    users = {u["id"]: u for u in all_pages(tok, "/api/users/?page_size=200")}
    mom_users = {i for i, u in users.items()
                 if "mom" in (u.get("username", "") + u.get("first_name", "")).lower()
                 or u.get("email", "").lower().startswith("davetta")}
    corr = {c["id"]: c["name"] for c in all_pages(tok, "/api/correspondents/?page_size=500")}
    types = {t["id"]: t["name"] for t in all_pages(tok, "/api/document_types/?page_size=500")}
    print(f"mom tags: {len(mom_tags)}  mom users: {len(mom_users)}")
    docs = {}
    if mom_tags:
        q = ",".join(map(str, sorted(mom_tags)))
        for d in all_pages(tok, f"/api/documents/?tags__id__in={q}&page_size=100"):
            docs[d["id"]] = d
    for uid in mom_users:
        for d in all_pages(tok, f"/api/documents/?owner__id={uid}&page_size=100"):
            docs[d["id"]] = d
    print(f"mom documents: {len(docs)}")
    OUT.mkdir(parents=True, exist_ok=True)
    seen, wrote, skipped = set(), 0, 0
    for i, d in sorted(docs.items()):
        name = d.get("original_file_name") or f"{i}.pdf"
        if not name.lower().endswith(".pdf"):
            skipped += 1   # Jason: "Her pdfs" -- PDFs only
            continue
        if DRY:
            wrote += 1
            continue
        req = urllib.request.Request(f"{pl.BASE}/api/documents/{i}/download/?original=true",
                                     headers={"Authorization": f"Token {tok}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        h = hashlib.sha256(data).hexdigest()
        if h in seen:
            skipped += 1
            continue
        seen.add(h)
        (OUT / f"{i}.pdf").write_bytes(data)
        side = {"paperless_id": i, "title": d.get("title"), "created": d.get("created"),
                "original_file_name": name, "sha256": h,
                "tags": [tags.get(t, t) for t in d.get("tags", [])],
                "correspondent": corr.get(d.get("correspondent")), "document_type": types.get(d.get("document_type")),
                "owner": (users.get(d.get("owner")) or {}).get("username")}
        (OUT / f"{i}.json").write_text(json.dumps(side, indent=1))
        wrote += 1
    print(f"{'would write' if DRY else 'wrote'}: {wrote}  skipped (not pdf / duplicate): {skipped}")


if __name__ == "__main__":
    main()
