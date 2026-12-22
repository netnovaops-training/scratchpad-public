"""ocr_pictures.py (12-22): screenshots inside Word files -> text, on the laptop. For lab papers whose proof is in the pictures."""
import base64, io, json, subprocess, zipfile
import docs_client as C
R = {json.loads(l)["id"]: json.loads(l) for l in open("../career-kb/data/school.jsonl", encoding="utf-8")}
with open("../career-kb/data/ocr.jsonl", "a", encoding="utf-8") as f:
    for i in (4734, 4736, 4922, 4923, 4955):
        b = subprocess.run(["ssh", "-p", "850", "server@100.64.0.10", f"docker exec paperless-ngx python3 -c \"import os,sys,base64;os.environ.setdefault('DJANGO_SETTINGS_MODULE','paperless.settings');import django;django.setup();from documents.models import Document;d=Document.objects.get(id={i});sys.stdout.write(base64.b64encode(open(d.source_path,'rb').read()).decode())\""], capture_output=True, text=True, timeout=120).stdout
        try: z = zipfile.ZipFile(io.BytesIO(base64.b64decode(b.splitlines()[-1])))
        except Exception as e: print(i, "not a Word zip", type(e).__name__); continue
        pics = [n for n in z.namelist() if n.startswith("word/media/") and n.lower().endswith((".png", ".jpg", ".jpeg"))][:12]; T = []
        for n in pics:
            try: T.append(C.job("md", only="laptop", name="p" + n[-5:].replace("/", ""), data=C.b64(z.read(n)), timeout=200)["md"].replace("<!-- image -->", "").strip())
            except ValueError: C.DOWN.clear()
        t = "\n\n".join(x for x in T if x); print("==", i, R[i]["title"].split("/")[-1], "| pictures", len(pics), "| letters", len(t)); print(t[:420].replace("\n", " "))
        if len(t) > 60: f.write(json.dumps({**R[i], "text": t[:15000], "chars": len(t), "how": "pictures"}) + "\n")
