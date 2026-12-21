"""patch_skillbank.py (2026-12-03): wire career.py (Mom's skills bank) into app.py, and let the tailor action use
her CONFIRMED skills. Backups: tools/app.py.before-skillbank, tools/skills.py.before-skillbank."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
p = root / "app.py"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('PUSH = None\n', 'PUSH = None\nimport career   # noqa: E402  Mom\'s skills bank (career helper step 1, 12-03)\n')
rep('_printer = {"t": 0, "v": None}\n', '_printer = {"t": 0, "v": None}\nBANK = career.SkillBank(DATA, LOCK)\n')
rep('        if path == "/api/push/key":',
    '        if path == "/api/skillbank":   # Mom\'s skills bank: suggested / confirmed / rejected\n'
    '            return self.send(200, BANK.load())\n'
    '        if path == "/api/push/key":')
rep('        if path in ("/api/push/subscribe", "/api/push/test") and self.writable():',
    r'''        if path in ("/api/skillbank/add", "/api/skillbank/mark") and self.writable():   # career helper, 12-03
            try:
                req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20000)))
            except ValueError:
                return self.send(400, {"error": "bad json"})
            if path == "/api/skillbank/mark":
                ok = BANK.mark(str(req.get("id", "")), str(req.get("status", "")))
                return self.send(200 if ok else 400, {"ok": ok})
            try:
                new = BANK.add_from(str(req.get("text", "")), str(req.get("source") or "Her own words"))
            except Exception as e:  # noqa: BLE001 -- PC off/busy: say so plainly
                print(f"skillbank failed: {type(e).__name__}: {str(e)[:150]}", flush=True)
                return self.send(503, {"error": "Jason's computer is off or busy right now. Try again later."})
            return self.send(200, {"new": new})
        if path in ("/api/push/subscribe", "/api/push/test") and self.writable():''')
rep(r'''            add(new, ("nicer", {"text": f"RESUME:\n{resume}\n\nJOB POSTING:\n{posting}"}, "job", "tailor"))''',
    r'''            mine = BANK.confirmed()   # skills she confirmed herself (career.py); never unconfirmed ones
            extra = ("\n\nHER CONFIRMED SKILLS (she said these herself):\n" + "\n".join("- " + k for k in mine)
                     if mine else "")
            add(new, ("nicer", {"text": f"RESUME:\n{resume}{extra}\n\nJOB POSTING:\n{posting}"}, "job", "tailor"))''')
p.write_text(s, encoding="utf-8", newline="\n")

q = root / "skills.py"
t = q.read_text(encoding="utf-8")
a = '"first), Skills (those the posting asks for that she really has), "'
assert t.count(a) == 1
t = t.replace(a, '"first), Skills (those the posting asks for that she really has: from her resume or the HER "\n'
                 '                                         "CONFIRMED SKILLS list), "')
q.write_text(t, encoding="utf-8", newline="\n")
print("patched")
