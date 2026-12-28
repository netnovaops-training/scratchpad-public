#!/usr/bin/env python3
"""jason_export.py (2026-12-25 autopilot, ticket P2-API-jason-own-print-dammit-his-pdfs step 1): copy JASON's PDFs
out of the NUC Paperless for his /jason area in Print Dammit. Made from mom_export.py (ticket 1413 part 4, which
stays as it was); only the selection, the output folder and the folder:jason tag differ.
Jason 12-21: "Mom may see his papers (no need to hide them)"; "his own /jason area so content, printing and saving
never cross with Mom". So every sidecar gets the Paperless tag "folder:jason": pd_index.py (12-21) files a paper
with that tag in his folder, never in Mom's.
Was (mom_export.py): copy Mom's PDFs out of the NUC Paperless for her USB drive.

Finds every Paperless document that is Jason's: a tag whose name starts with "Jason", or owned by the Paperless
user admin / an email starting with user. Never a "Mom" tagged paper (those stay with mom_export.py). Downloads each ORIGINAL
(not the archive copy) plus a sidecar <id>.json with title, created date, tags (names), correspondent, type, owner.
Writes to ~/sandbox/jason-export/ (dedup by sha256). Nothing is sent to her Pi by this script.
Read-only on Paperless (GET only). Uses the admin token from paperless_people.admin_token() (Pass, never printed).
Usage: python3 jason_export.py [--dry-run]   Outcome: see the ticket History (dry-run counts 2026-12-25).
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402  (BASE, api())
import paperless_people as people  # noqa: E402  (admin_token())

OUT = Path.home() / "sandbox" / "jason-export"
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
    mom_tags = {i for i, n in tags.items() if n.lower().startswith("jason")}   # name kept from mom_export: = Jason's tags
    not_mine = {i for i, n in tags.items() if n.lower().startswith("mom")}   # a Mom-tagged paper is hers, skip it
    # 2026-12-25 autopilot (step 2, recommended default recorded on the ticket): the first dry run matched 1227 PDFs, but
    # most are not "his papers": 253 release-work + 129 website-setup-docs-review + 228 Projects + 22 nuc-files are
    # project/ticket write-ups, 138 carry the Robin tag (Robin's papers, not Mom's to read), 363 are tagged private.
    # Mom may see what lands here (Jason 12-21), so these stay out until Jason says otherwise on the ticket.
    SKIP = {"private", "robin", "release-work", "website-setup-docs-review", "projects", "nuc-files"}
    not_mine |= {i for i, n in tags.items() if n.lower() in SKIP}
    users = {u["id"]: u for u in all_pages(tok, "/api/users/?page_size=200")}
    mom_users = {i for i, u in users.items()
                 if u.get("username", "").lower() == "admin"
                 or u.get("email", "").lower().startswith("user")}
    # 2026-12-25 autopilot: owner match dropped. The Jason user owns ~4000 docs that are not his papers (he uploads
    # everything, incl. ticket PDFs), so the dry run went 1227 -> 1795 PDFs with it. Jason tags only.
    mom_users = set()
    corr = {c["id"]: c["name"] for c in all_pages(tok, "/api/correspondents/?page_size=500")}
    types = {t["id"]: t["name"] for t in all_pages(tok, "/api/document_types/?page_size=500")}
    print(f"jason tags: {len(mom_tags)}  jason users: {len(mom_users)}")
    docs = {}
    if mom_tags:
        q = ",".join(map(str, sorted(mom_tags)))
        for d in all_pages(tok, f"/api/documents/?tags__id__in={q}&page_size=100"):
            docs[d["id"]] = d
    for uid in mom_users:
        for d in all_pages(tok, f"/api/documents/?owner__id={uid}&page_size=100"):
            docs[d["id"]] = d
    docs = {i: d for i, d in docs.items() if not (set(d.get("tags", [])) & not_mine)}
    print(f"jason documents: {len(docs)}")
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
                "tags": [tags.get(t, t) for t in d.get("tags", [])] + ["folder:jason"],
                "correspondent": corr.get(d.get("correspondent")), "document_type": types.get(d.get("document_type")),
                "owner": (users.get(d.get("owner")) or {}).get("username")}
        (OUT / f"{i}.json").write_text(json.dumps(side, indent=1))
        wrote += 1
    print(f"{'would write' if DRY else 'wrote'}: {wrote}  skipped (not pdf / duplicate): {skipped}")


if __name__ == "__main__":
    main()
