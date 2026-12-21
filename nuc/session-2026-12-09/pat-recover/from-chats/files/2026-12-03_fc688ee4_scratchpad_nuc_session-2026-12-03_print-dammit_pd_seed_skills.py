#!/usr/bin/env python3
"""pd_seed_skills.py (2026-12-03): suggest skills for Mom's skills bank from papers ABOUT her work in Paperless.

Career helper step 1 (Jason 12-03 "Yes both"). Sends the OCR text of the chosen Paperless documents to pat's
POST /api/skillbank/add (as Mom; the NUC is the only address pat trusts). pat's career.py asks the PRIVATE model,
keeps only skills whose quote is really in the text, and lists them as SUGGESTED: nothing is used on a resume until
Mom taps "Yes, that is me" in Print Dammit. Re-running adds nothing new (known skills are skipped).
Default documents: 3447 (letter of recommendation from Jason, preschool driver). Prints counts + skill names only.
Paperless: http://localhost:8000/paperless, hermes-docs token (view + add), read at run time, never printed.
Usage: python3 pd_seed_skills.py [doc_id ...]       Status: written 2026-12-03.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

os.environ.setdefault("PAPERLESS_BASE", "http://localhost:8000/paperless")
sys.path.insert(0, str(Path.home()))
import paperless_load as pl  # noqa: E402

PAT = "http://100.64.0.17:8790/api/skillbank/add"
H = {"X-Auth-Email": "user5@example.com", "X-Requested-With": "printdammit", "Content-Type": "application/json"}


def main():
    ids = [int(a) for a in sys.argv[1:] if a.isdigit()] or [3447]
    tok = pl.token()
    for i in ids:
        d = pl.api(tok, f"/api/documents/{i}/")
        text, title = (d.get("content") or "").strip(), (d.get("title") or f"Paperless {i}").replace("Mom: ", "")
        body = json.dumps({"text": text[:8000], "source": f"{title} (Paperless {i})"}).encode()
        with urllib.request.urlopen(urllib.request.Request(PAT, data=body, headers=H, method="POST"), timeout=600) as r:
            new = json.load(r)["new"]
        print(f"{i}: {len(new)} suggested: " + "; ".join(x["skill"] for x in new))


if __name__ == "__main__":
    main()
