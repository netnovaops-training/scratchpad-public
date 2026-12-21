"""Print the user messages and the last assistant texts of a Claude Code transcript (jsonl). argv: file, n_user, n_asst."""
import json, sys
f, nu, na = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
users, asst, todos, title = [], [], None, None
for line in open(f, encoding="utf-8", errors="replace"):
    try: e = json.loads(line)
    except Exception: continue
    if e.get("type") == "summary": title = e.get("summary")
    m = e.get("message") or {}
    c = m.get("content")
    if e.get("type") == "user" and not e.get("isMeta"):
        if isinstance(c, str): t = c
        elif isinstance(c, list): t = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
        else: t = ""
        t = t.strip()
        if t and not t.startswith("<") and "tool_use_id" not in t: users.append((e.get("timestamp", "")[:16], t[:600]))
    if e.get("type") == "assistant" and isinstance(c, list):
        for x in c:
            if x.get("type") == "text" and x["text"].strip(): asst.append((e.get("timestamp", "")[:16], x["text"][:1800]))
            if x.get("type") == "tool_use" and x.get("name") in ("TodoWrite", "TaskCreate", "TaskUpdate"): todos = x.get("input")
print("TITLE:", title)
print("=== USER (last %d of %d)" % (nu, len(users)))
for ts, t in users[-nu:]: print(f"[{ts}] {t}\n")
print("=== ASSISTANT (last %d)" % na)
for ts, t in asst[-na:]: print(f"[{ts}] {t}\n")
print("=== LAST TODOS:", json.dumps(todos)[:2500] if todos else None)
