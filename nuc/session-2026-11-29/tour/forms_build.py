#!/usr/bin/env python3
"""forms_build.py [--push] -- put the state's PDF forms on the tour Forms page (T1107, 2026-11-29).

Why by hand: otda.ny.gov times out and health.ny.gov answers 403 to scripts from this network (checked 2026-11-29
from the PC and the NUC), so Jason saves each PDF in his browser into D:\\scratchpad\\nuc\\forms-inbox\\ (any file
name that contains 2921, 4826, 3421 or 4220). This script then:
  1. checks each file really is a PDF (starts with %PDF), keeps its SHA-256,
  2. lists its fill-in boxes with forms_fields.js (pdf-lib, node),
  3. writes tour/forms/<id>.pdf + <id>.fields.json and forms.json with "local": true, the copy date and hash,
  4. --push copies them to the NUC (tour/forms/ and tour/capital/forms.json).
A form without boxes still gets "local": true: the page then offers the blank copy to print.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
INBOX = Path(r"D:\scratchpad\nuc\forms-inbox")
OUT = HERE / "build" / "tour-forms"
CODES = {"2921": "ldss-2921", "4826": "ldss-4826", "3421": "ldss-3421", "4220": "doh-4220"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cat = json.loads((HERE / "forms_capital.json").read_text(encoding="utf-8"))
    by_id = {f["id"]: f for f in cat}
    # "-DD" / "_dd_" files are the fillable accessible versions: process them last so they win over flat copies
    for pdf in sorted(INBOX.glob("*.pdf"), key=lambda p: ("dd" in p.name.lower(), p.name)) if INBOX.exists() else []:
        fid = next((v for k, v in CODES.items() if k in pdf.name and "4826A" not in pdf.name.upper()), None)
        if not fid:
            print("skip (no known form number):", pdf.name)
            continue
        data = pdf.read_bytes()
        if not data.startswith(b"%PDF"):
            print("skip (not a PDF, maybe a blocked page):", pdf.name)
            continue
        shutil.copy(pdf, OUT / f"{fid}.pdf")
        r = subprocess.run(["node", str(HERE / "forms_fields.js"), str(OUT / f"{fid}.pdf"), str(OUT / f"{fid}.fields.json")],
                           cwd=HERE, capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
        if r.returncode:
            continue
        n = len(json.loads((OUT / f"{fid}.fields.json").read_text(encoding="utf-8"))["fields"])
        # 2026-11-29: the standard state PDFs Jason saved have NO fill-in boxes (pdf-lib: 0 fields in all four); the
        # page then offers a blank copy to print. The accessible "-DD" versions are the fillable ones.
        by_id[fid].update(local=True, fillable=n > 0, copied=date.today().isoformat(), sha256=hashlib.sha256(data).hexdigest())
    (OUT / "forms.json").write_text(json.dumps(cat, indent=1), encoding="utf-8")
    print("local:", [f["id"] for f in cat if f.get("local")])
    if "--push" in sys.argv:
        files = [str(p) for p in OUT.glob("*") if p.suffix in (".pdf", ".json") and p.name != "forms.json"]
        if files:
            subprocess.run(["scp", "-q", *files, "server@100.64.0.10:nuc-homelab/web/public/tour/forms/"], check=True)
        subprocess.run(["scp", "-q", str(OUT / "forms.json"), "server@100.64.0.10:nuc-homelab/web/public/tour/capital/forms.json"], check=True)
        print("pushed")


if __name__ == "__main__":
    main()
