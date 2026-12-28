"""job.py (12-22): one document job. stdin = one JSON line, stdout = one JSON line. Files travel as base64. Nothing is kept.
ops: ping | md {name,data} -> markdown | pdf {md|html} -> data | docx {md} -> data | embed {texts} | ask {prompt,json}
Only these ops exist: a caller with the job key can not run anything else on this machine."""
import base64, html, json, os, re, subprocess, sys, tempfile, time, urllib.request, uuid
B = {"gotenberg": os.environ.get("GOTENBERG", "http://docs-gotenberg:3000"), "docling": os.environ.get("DOCLING", "http://docs-docling:5001"), "ollama": os.environ.get("OLLAMA", "http://docs-ollama:11434")}
MAX = 60_000_000; MODEL = os.environ.get("MODEL", "phi4-mini:latest")
CSS = "@page{size:Letter;margin:.7in .8in}body{font:11.5pt/1.45 'Times New Roman','Liberation Serif',serif;color:#000}h1{font-size:21pt;margin:0 0 6px}h2{font-size:14pt;margin:14px 0 4px;border-bottom:1px solid #1f3a5f;color:#1f3a5f}h3{font-size:12pt;margin:10px 0 2px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #777;padding:4px 7px;text-align:left;vertical-align:top}pre{white-space:pre-wrap;font-size:9.5pt}h1,h2,h3{break-after:avoid}tr,li{break-inside:avoid}"
def post(url, parts=None, js=None, t=600):
    if js is not None: body, ct = json.dumps(js).encode(), "application/json"
    else:
        b = uuid.uuid4().hex; ct = f"multipart/form-data; boundary={b}"; body = b""
        for n, fn, v in parts: body += (f'--{b}\r\nContent-Disposition: form-data; name="{n}"' + (f'; filename="{fn}"' if fn else "") + "\r\n\r\n").encode() + (v if isinstance(v, bytes) else str(v).encode()) + b"\r\n"
        body += f"--{b}--\r\n".encode()
    with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": ct}), timeout=t) as r: return r.read()
def up(n, p):
    try: urllib.request.urlopen(B[n] + p, timeout=4).read(200); return True
    except OSError: return False
def to_md(j):
    raw = base64.b64decode(j["data"]); name = re.sub(r"[^\w.-]", "_", os.path.basename(j.get("name") or "file.pdf"))[-80:]
    if len(raw) > MAX: raise ValueError("That file is over 60 MB.")
    if name.lower().endswith((".md", ".txt")): return raw.decode("utf-8", "replace"), "text"
    if not j.get("fast") and up("docling", "/health"):
        try:
            r = json.loads(post(B["docling"] + "/v1/convert/file", [("files", name, raw), ("to_formats", None, "md"), ("image_export_mode", None, "placeholder"), ("do_ocr", None, "true"), ("table_mode", None, "accurate")]))
            t = (r.get("document") or {}).get("md_content") or ""
            if t.strip(): return t, "docling"
        except (OSError, ValueError): pass
    with tempfile.NamedTemporaryFile(suffix="-" + name, delete=False) as f: f.write(raw)
    r = subprocess.run([sys.executable, "-c", "import sys;from markitdown import MarkItDown;print(MarkItDown(enable_plugins=False).convert_local(sys.argv[1]).text_content)", f.name], capture_output=True, text=True, timeout=300); os.unlink(f.name)
    if not r.stdout.strip(): raise ValueError("No words could be read from that file.")
    return r.stdout, "markitdown"
def to_pdf(j):
    h = j.get("html")
    if not h:
        import markdown
        h = f"<!doctype html><html lang=en><meta charset=utf-8><title>Document</title><style>{CSS}</style><body>" + markdown.markdown(html.escape(j["md"], quote=False).replace("&gt;", ">"), extensions=["tables", "sane_lists", "fenced_code"]) + "</body></html>"
    d = post(B["gotenberg"] + "/forms/chromium/convert/html", [("files", "index.html", h), ("preferCssPageSize", None, "true"), ("printBackground", None, "true")], t=120)
    if not d.startswith(b"%PDF-"): raise ValueError("The PDF maker did not answer.")
    return d
def main():
    t0 = time.time(); j = json.loads(sys.stdin.buffer.readline(MAX * 2)); op = j.get("op")
    if op == "ping": r = {"host": os.environ.get("HOST_NAME", "docs"), "gotenberg": up("gotenberg", "/health"), "docling": up("docling", "/health"), "model": up("ollama", "/api/version")}
    elif op == "md": m, how = to_md(j); r = {"md": m, "how": how}
    elif op == "pdf": r = {"data": base64.b64encode(to_pdf(j)).decode()}
    elif op == "docx":
        p = f"/tmp/{uuid.uuid4().hex}.docx"; x = subprocess.run([sys.executable, "/app/make_docx.py", p], input=j["md"].encode(), capture_output=True, timeout=60)
        if x.returncode: raise ValueError("The Word file could not be made.")
        r = {"data": base64.b64encode(open(p, "rb").read()).decode()}; os.unlink(p)
    elif op == "embed": r = {"vectors": json.loads(post(B["ollama"] + "/api/embed", js={"model": "nomic-embed-text", "input": j["texts"][:200]}, t=120))["embeddings"]}
    elif op == "ask": r = {"text": json.loads(post(B["ollama"] + "/api/chat", js={"model": MODEL, "stream": False, "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 700}, **({"format": "json"} if j.get("json") else {}), "messages": [{"role": "user", "content": str(j["prompt"])[:24000]}]}, t=400))["message"]["content"]}
    else: raise ValueError("Unknown job.")
    return {"ok": True, "secs": round(time.time() - t0, 2), **r}
if __name__ == "__main__":
    try: out = main()
    except ValueError as e: out = {"ok": False, "error": str(e)[:200]}
    except Exception as e: out = {"ok": False, "error": "That job failed: " + type(e).__name__}
    print(json.dumps(out))
