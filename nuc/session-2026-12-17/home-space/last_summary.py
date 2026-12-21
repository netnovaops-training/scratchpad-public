"""Print a transcript's last compaction summary, the user/assistant texts after it, and the last todo list. argv: file."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
rows = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try: rows.append(json.loads(line))
    except Exception: pass
def text(e):
    c = (e.get("message") or {}).get("content")
    if isinstance(c, str): return c
    if isinstance(c, list): return " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return ""
idx = max((i for i, e in enumerate(rows) if e.get("type") == "user" and "This session is being continued" in text(e)), default=0)
print(text(rows[idx])[:30000])
print("\n######## AFTER SUMMARY")
todos = None
for e in rows[idx + 1:]:
    t = text(e).strip()
    if e.get("type") == "user" and t and not t.startswith("<"): print(f"\n[USER {e.get('timestamp','')[:16]}] {t[:1500]}")
    if e.get("type") == "assistant" and t: print(f"[A] {t[:700]}")
    for x in ((e.get("message") or {}).get("content") or []) if isinstance((e.get("message") or {}).get("content"), list) else []:
        if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") in ("TodoWrite",): todos = x.get("input")
print("\nTODOS:", json.dumps(todos)[:3000] if todos else None)
