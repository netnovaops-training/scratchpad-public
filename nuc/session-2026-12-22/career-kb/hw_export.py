"""hw_export.py (12-22): runs inside paperless-ngx's Django shell (read-only). Prints one JSON line per school,
certification or job paper: id, title, created, sha256, chars, text (first 12k + last 3k characters).
Paperless already OCR'd every scan and image, so nothing is converted twice."""
import json, re
from documents.models import Document
PAT = re.compile(r"^(PDF|Word|Slides|Spreadsheets|Text)/(School - |Certifications|Jobs and Resumes)")
for d in Document.objects.all().order_by("id").iterator():
    tags = list(d.tags.values_list("name", flat=True))
    if not (PAT.match(d.title or "") or "Jasons Essay" in tags):
        continue
    t = d.content or ""
    print("@@" + json.dumps({"id": d.id, "title": d.title, "created": str(d.created)[:10], "tags": tags,
          "sha": getattr(d, "checksum", ""), "pages": d.page_count, "chars": len(t),
          "text": t if len(t) < 15000 else t[:12000] + "\n[...]\n" + t[-3000:]}))
