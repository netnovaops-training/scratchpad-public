"""patch_memories.py (2026-12-03): step 4, Hermes shared memories (Jason: "Share them, as I may need to help her").
Every page the skills make leaves one short memory on pat (DATA/memories.jsonl): title, the checked facts, to-dos.
Only the cleaned, number-checked facts (never the whole document). GET /api/memories?since=<unix> serves them to the
NUC (the only trusted peer); the PC's pd_to_hermes.py pulls them through the NUC into Hermes (Mom's store + one
rolling "Mom's papers" fact in Jason's)."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "app.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('''    note = f"{d['kind']}" + (''', '''    remember_page(d)
    note = f"{d['kind']}" + (''')
rep('''def new_item(''', '''def remember_page(d):
    """One memory line for Hermes from a finished skill page (checked facts only)."""
    lines = [d["subtitle"]] if d["subtitle"] else []
    lines += [d["callout"]] if d["callout"] else []
    lines += [f"{k}: {v}" for k, v in d["facts"]]
    lines += [f"To do: {t}" for t in d["todo"]]
    if d["total"]:
        lines.append(f"Total: {d['total']}")
    rec = {"at": int(time.time()), "kind": d["kind"], "summary": f"{d['kind'].upper()}: {d['title']}"[:90],
           "body": "\\n".join(lines)[:2000]}
    with LOCK, open(DATA / "memories.jsonl", "a") as f:
        f.write(json.dumps(rec) + chr(10))


def new_item(''')
rep('''        if path == "/api/feedback":   # tuning report''', '''        if path == "/api/memories":   # Hermes sync (PC via NUC): memories newer than ?since=<unix>
            since = int((re.search(r"since=(\\\\d{1,12})", self.path) or [0, "0"])[1])
            rows = []
            try:
                for line in (DATA / "memories.jsonl").read_text().splitlines():
                    r = json.loads(line)
                    if r["at"] > since:
                        rows.append(r)
            except (OSError, ValueError):
                pass
            return self.send(200, rows[-500:])
        if path == "/api/feedback":   # tuning report''')
p.write_text(s, encoding="utf-8", newline="\n")
print("patched")
