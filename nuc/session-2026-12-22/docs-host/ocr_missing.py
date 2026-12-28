"""ocr_missing.py (12-22): school papers Paperless could not read -> the laptop's document reader -> ../career-kb/data/ocr.jsonl. Counts on screen only."""
import base64, json, subprocess, sys, time
from pathlib import Path
import docs_client as C
R = [json.loads(l) for l in open("../career-kb/data/school.jsonl", encoding="utf-8")]; M = [r for r in R if r["chars"] < 60]
out = Path("../career-kb/data/ocr.jsonl"); done = {json.loads(l)["id"] for l in open(out, encoding="utf-8")} if out.exists() else set(); ok = bad = 0; t0 = time.time()
with open(out, "a", encoding="utf-8") as f:
    for r in M:
        if r["id"] in done: continue
        b = subprocess.run(["ssh", "-p", "850", "server@100.64.0.10", f"docker exec paperless-ngx python3 -c \"import os,sys,base64;os.environ.setdefault('DJANGO_SETTINGS_MODULE','paperless.settings');import django;django.setup();from documents.models import Document;d=Document.objects.get(id={int(r['id'])});p=d.archive_path if d.archive_path and os.path.exists(d.archive_path) else d.source_path;sys.stdout.write(os.path.basename(str(p))+'|'+base64.b64encode(open(p,'rb').read()).decode())\""], capture_output=True, text=True, timeout=120).stdout
        n, _, d = b.rpartition("|")
        try: j = C.job("md", only="laptop", name=n.splitlines()[-1], data=d, timeout=400); t = j["md"].replace("<!-- image -->", "").strip()
        except (ValueError, IndexError) as e: bad += 1; print("skip", r["id"], str(e)[:70]); C.DOWN.clear(); continue
        ok += len(t) > 60; f.write(json.dumps({**r, "text": t[:15000], "chars": len(t), "how": j["how"]}) + "\n"); f.flush(); print(r["id"], len(t), "letters", j["secs"], "s", j["how"], r["title"].split("/")[-1][:50])
print(json.dumps({"papers": len(M), "read_now": ok, "failed": bad, "secs": round(time.time() - t0)}))
