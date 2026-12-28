"""12-21 AFK (Jason: "Can the share also ... send outside"): POST /api/share/out emails a paper to any address
(PDF attached by NUC pd_mailq.py, Reply-To = the sender), 20 a day per person, same can-see rule as family sends.
Run on msdee in ~/print-dammit AFTER patch_secfix.py; idempotent."""
from pathlib import Path
def edit(fn, pairs, add=""):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:60]); s = s.replace(a, b, 1)
    if add and add.strip()[:40] not in s: s += add
    p.write_text(s)
DOC = '  POST /api/share/out {kind, ref, email}  -> email the PDF to someone OUTSIDE the family (Jason 12-21: "the option to\n                                             send outside"); replies go to the sender; 20 a day per person\n'
CONSTS = 'OUTSIDE = """create table if not exists share_out(id integer primary key, from_email text not null, to_addr text not null,\n  kind text not null, ref text not null, made real not null)"""\nEMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(\\.[A-Za-z0-9-]{1,63})+")\nPER_DAY = 20\n\n\n'
TAIL = '\n\ndef title_of(kind, ref, email, app):\n    """The paper\'s name if this person may send it, else None (same rule as sending to family)."""\n    if kind == "item":\n        it = next((i for i in app.load() if i["id"] == ref and app.can_see(i, email)), None) if re.fullmatch(r"[0-9a-f]{16}", ref) else None\n        return it and it.get("name")\n    if kind == "paper" and re.fullmatch(r"\\d{1,7}", ref) and find.may_open(db(), int(ref), email):\n        row = db().execute("select title from files where id=?", (int(ref),)).fetchone()\n        return row and row["title"]\n    return None\n\n\ndef outside(h, b, email, app):\n    """Email one paper (PDF attached by the NUC sender) to any address. Replies go to the sender\'s own mailbox."""\n    kind, ref, to = b.get("kind"), str(b.get("ref") or ""), str(b.get("email") or "").strip()[:120]\n    if not EMAIL.fullmatch(to) or to.lower().endswith(".local"):\n        h.send(400, {"error": "That email address doesn\'t look right."})\n        return True\n    title = title_of(kind, ref, email, app)\n    if not title:\n        h.send(404, {"error": "That paper is gone."})\n        return True\n    c = db()\n    if c.execute("select count(*) from share_out where from_email in (%s) and made>?" % ",".join("?" * len(mine(email))),\n                 (*mine(email), time.time() - 86400)).fetchone()[0] >= PER_DAY:\n        h.send(429, {"error": "That\'s a lot for one day. Try again tomorrow, or ask Jason."})\n        return True\n    c.execute("insert into share_out(from_email,to_addr,kind,ref,made) values(?,?,?,?,?)", (email, to, kind, ref, time.time()))\n    c.commit()\n    me = PEOPLE.get(email, "Someone")\n    __import__("mailq").queue(app, kind, ref, to, str(title)[:120], me, reply="" if email.endswith(".local") else email)\n    h.send(200, {"ok": True, "to": to})\n    return True\n'
edit("shares.py", [
  ("  POST /api/share/askdone {id}            -> the one asked clears it once it is scanned and sent\n",
   "  POST /api/share/askdone {id}            -> the one asked clears it once it is scanned and sent\n" + DOC),
  ("def db():\n    c = find.db()\n", CONSTS + "def db():\n    c = find.db()\n    c.execute(OUTSIDE)\n"),
  ("    if path == \"/api/share/ask\":\n        return ask(h, b, email, app)\n",
   "    if path == \"/api/share/ask\":\n        return ask(h, b, email, app)\n    if path == \"/api/share/out\":\n        return outside(h, b, email, app)\n"),
], TAIL)
edit("mailq.py", [
  ("def queue(app, kind, ref, to, name, frm):", "def queue(app, kind, ref, to, name, frm, reply=\"\"):"),
  ('            q.append({"id": ref, "kind": kind, "to": to, "name": name, "from": frm, "at": int(time.time()), "sent": 0})',
   '            q.append({"id": ref, "kind": kind, "to": to, "name": name, "from": frm, "at": int(time.time()), "sent": 0,\n'
   '                      **({"reply": reply} if reply else {})})   # outside sends: replies go to the sender'),
])
edit("app.py", [('"/api/share/ask", "/api/share/askdone"):', '"/api/share/ask", "/api/share/askdone", "/api/share/out"):')])
print("patched")
