#!/usr/bin/env python3
"""docs_mcp.py (12-22): the home document tools as an MCP server. Standard library only over stdin/stdout for Claude Code on the PC; docs_mcp_http.py
serves the same tools to Hermes. Reads files only from READ folders, writes only to OUT. No port, no cloud."""
import base64, json, os, re, sys
from pathlib import Path
from docs_client import b64, job
READ = [Path(p).resolve() for p in os.environ.get("DOCS_READ", r"D:\ai-stack\All-Documents;C:\Users\USER\Documents;C:\Users\USER\Downloads;D:\scratchpad").split(os.environ.get("DOCS_SEP", ";"))]
OUT = Path(os.environ.get("DOCS_OUT", r"D:\ai-stack\All-Documents\Made by Hermes"))
KINDS = {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".md", ".txt"}
def find(path):
    p = Path(path); c = [p] if p.is_absolute() else [r / path for r in READ]
    for x in c:
        x = x.resolve()
        if x.is_file() and x.suffix.lower() in KINDS and any(x.is_relative_to(r) for r in READ): return x
    raise ValueError("I can't open that file. It has to be a document in one of the allowed folders.")
def save(name, ext, data):
    OUT.mkdir(parents=True, exist_ok=True); n = re.sub(r"[^\w .()-]", "", str(name)).strip(" .")[:80] or "document"; p = OUT / f"{n}{ext}"; k = 2
    while p.exists(): p = OUT / f"{n} ({k}){ext}"; k += 1
    p.write_bytes(data); return p
def to_markdown(path, save_copy=False):
    """Read a PDF, scan, photo, Word, Excel or PowerPoint file as Markdown (tables and scanned pages included)."""
    p = find(path); r = job("md", name=p.name, data=b64(p.read_bytes())); note = f"[read on the {r['machine']} with {r['how']} in {r['secs']} s]"
    if save_copy: note += f" saved: {save(p.stem, '.md', r['md'].encode())}"
    return note + "\n\n" + (r["md"] if len(r["md"]) < 60000 else r["md"][:60000] + "\n\n[cut here: the file is longer; ask for save_copy]")
def make_pdf(markdown, name="document"):
    """Make a clean PDF from Markdown."""
    r = job("pdf", md=str(markdown)[:900000]); return f"Made {save(name, '.pdf', base64.b64decode(r['data']))} on the {r['machine']} in {r['secs']} s"
def make_word(markdown, name="document"):
    """Make a Word file from Markdown."""
    r = job("docx", md=str(markdown)[:900000]); return f"Made {save(name, '.docx', base64.b64decode(r['data']))} on the {r['machine']} in {r['secs']} s"
def machines():
    """Which document machines are on and what each can do."""
    out = []
    for h in ("laptop", "nuc"):
        try: r = job("ping", timeout=20, only=h); out.append(f"{h}: on | PDF maker {'yes' if r['gotenberg'] else 'no'} | scans and tables {'yes' if r['docling'] else 'no'} | small AI model {'yes' if r['model'] else 'no'}")
        except ValueError: out.append(f"{h}: not answering")
    return "\n".join(out)
S = {"type": "string"}; T = {"to_markdown": (to_markdown, {"path": S, "save_copy": {"type": "boolean"}}, ["path"]), "make_pdf": (make_pdf, {"markdown": S, "name": S}, ["markdown"]), "make_word": (make_word, {"markdown": S, "name": S}, ["markdown"]), "machines": (machines, {}, [])}
def handle(m):
    mid, me, p = m.get("id"), m.get("method"), m.get("params") or {}; ok = lambda r: {"jsonrpc": "2.0", "id": mid, "result": r}  # noqa: E731
    if mid is None: return None
    if me == "initialize": return ok({"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "docs", "version": "1.0"}})
    if me == "ping": return ok({})
    if me == "tools/list": return ok({"tools": [{"name": n, "description": f.__doc__, "inputSchema": {"type": "object", "properties": pr, "required": rq}} for n, (f, pr, rq) in T.items()]})
    if me == "tools/call" and p.get("name") in T:
        f, pr, _ = T[p["name"]]
        try: t, bad = f(**{k: v for k, v in (p.get("arguments") or {}).items() if k in pr}), False
        except ValueError as e: t, bad = str(e), True
        except Exception as e: t, bad = "That did not work: " + type(e).__name__, True   # noqa: BLE001
        return ok({"content": [{"type": "text", "text": t}], "isError": bad})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "unknown method or tool"}}
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try: r = handle(json.loads(line))
        except ValueError: r = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "bad JSON"}}
        if r: print(json.dumps(r), flush=True)
