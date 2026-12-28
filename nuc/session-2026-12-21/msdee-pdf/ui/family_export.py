#!/usr/bin/env python3
"""family_export.py (12-21 AFK, Jason: "/jason ... includes all our information"; Zanetta's own Z folder):
copy Jason's or Zanetta's PDFs out of the NUC Paperless for msdee, tagged folder:jason / folder:zanetta so Find puts
them in the right folder (Mom sees mom+zanetta, Jason sees mom+jason+zanetta, Zanetta sees all).

Same steps as ~/sandbox/mom_export.py (read-only GET, original file, sidecar <id>.json), plus:
- jason = tag "Jason" WITHOUT any homelab/tickets/website tag (those are work notes, not papers);
  casey   = tags "Casey", "Casey library", "Casey sources", "Casey's guides".
- PDFs only. SKIPS anything whose title or file name looks private (tax forms, W-2/1099/1095, bank, statements,
  debt/credit/loan, medical, passport/license/birth certificate, passwords/keys, vouchers). Skipped titles listed.
- --limit N per run (msdee is a Pi 4: a nightly run of ~40 keeps it cool). Already exported ids are skipped.
Writes ~/sandbox/family-export/<who>/; msdee pd_import_incoming.py then loads them (rsync to incoming/ by hand/cron).
Usage: python3 family_export.py jason|casey [--dry-run] [--limit 40]
Status 12-21: written; DRY RUN ONLY until Jason OKs the list (his W-2 etc. would be visible to Zanetta).
"""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402
import paperless_people as people  # noqa: E402

WHO = sys.argv[1] if len(sys.argv) > 1 else ""
DRY = "--dry-run" in sys.argv
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 40
TECH = {"homelab-docs", "release-work", "closed-tickets", "Projects", "nuc-files", "website-setup-docs-review",
        "website-setup-docs", "api-docs", "ai-stack-notes", "wwwroot", "pi-files", "website-handoff", "pc-to-linux",
        "pfsense-migration", "backup-day-2026-10-07", "github-walkthrough", "Hermes training", "mac-build-sproutpals",
        "Ticket stats", "#legacy"}
PICK = {"jason": lambda n: "Jason" in n and not n & TECH,
        "casey": lambda n: bool(n & {"Casey", "Casey library", "Casey sources", "Casey's guides"})}
FOLDER = {"jason": "folder:jason", "casey": "folder:zanetta"}
PRIVATE = re.compile(r"\b(w-?2|\d{4}w2|1099|1095|tax|irs|ssn|social security|bank|statement|debtor|debt|credit|loan|"
                     r"mortgage|medical|health record|lab result|passport|licen[cs]e|birth cert|password|passkey|key|"
                     r"voucher|pin|account|routing|pay ?stub|payroll|insurance|budget|money and bills|pay and taxes|receipt|invoice|"
                     r"legal|court|lease|rental|id card|dd-?214|va claim|disability)", re.I)
OK_JASON = r"(PDF/(Certifications|School - [^/]+|Jobs and Resumes|Family and Friends)/|Family/(jason-shelf|guides)/)"
OUT = Path.home() / "sandbox" / "family-export" / WHO


def all_pages(tok, path):
    while path:
        d = pl.api(tok, path)
        yield from d.get("results", [])
        nxt = d.get("next")
        path = ("/api" + nxt.split("/api", 1)[1]) if nxt else None


def main():
    if WHO not in PICK:
        raise SystemExit("usage: family_export.py jason|casey [--dry-run] [--limit N]")
    tok = people.admin_token()
    tags = {t["id"]: t["name"] for t in all_pages(tok, "/api/tags/?page_size=500")}
    docs = [d for d in all_pages(tok, "/api/documents/?page_size=100&ordering=-created")
            if PICK[WHO]({tags.get(t, "") for t in d.get("tags", [])})]
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = [d for d in docs if (d.get("original_file_name") or "").lower().endswith(".pdf")]
    private = [d for d in pdf if PRIVATE.search(f"{d.get('title')} {d.get('original_file_name')}")]
    if WHO == "jason":   # allow-list of folders (12-21): papers others may read; Health/Other/Tech/Robin stay out
        pdf = [d for d in pdf if re.match(OK_JASON, d.get("title") or "")]
    if WHO == "casey":   # 12-21: her health papers stay out
        pdf = [d for d in pdf if not (d.get("title") or "").startswith("PDF/Health")]
    todo = [d for d in pdf if d not in private and not (OUT / f"{d['id']}.json").exists()
            and not (OUT.parent / f"{WHO}-skipped" / f"{d['id']}.json").exists()]
    print(f"{WHO}: {len(docs)} papers, {len(pdf)} PDFs, {len(private)} skipped as private, {len(todo)} to send")
    print("skipped (titles):", [d["title"][:45] for d in private][:40])
    import collections
    print("to send, by folder:", collections.Counter("/".join((d["title"] or "").split("/")[:2]) if "/" in (d["title"] or "") else "(no folder)" for d in todo).most_common(30))
    seen, wrote = set(), 0
    for d in todo[:LIMIT]:
        if DRY:
            wrote += 1
            continue
        req = urllib.request.Request(f"{pl.BASE}/api/documents/{d['id']}/download/?original=true",
                                     headers={"Authorization": f"Token {tok}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        h = hashlib.sha256(data).hexdigest()
        if h in seen or len(data) > 15 * 2**20:   # 12-21: big textbooks are too heavy for the Pi to read
            continue
        seen.add(h)
        (OUT / f"{d['id']}.pdf").write_bytes(data)
        (OUT / f"{d['id']}.json").write_text(json.dumps({"paperless_id": d["id"], "title": d.get("title"),
            "created": d.get("created"), "original_file_name": d.get("original_file_name"), "sha256": h,
            "tags": [FOLDER[WHO]]}, indent=1))
        wrote += 1
    print(f"{'would write' if DRY else 'wrote'}: {wrote} (limit {LIMIT})")


if __name__ == "__main__":
    main()
