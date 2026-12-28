"""12-21 AFK security review fixes (review in README): Mom (the only limited view) could reach Jason-folder papers and
items through side routes. Same "can see" rule as /api/state everywhere; device token out of the request log;
NUC/PC feeds (outbox, memories, feedback report) Jason only; visits and paper print/feedback folder-checked;
share ref strict digits + may_open. Run on msdee in ~/print-dammit; idempotent."""
from pathlib import Path
def edit(fn, pairs):
    p = Path(fn); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (fn, a[:70]); s = s.replace(a, b, 1)
    p.write_text(s)

edit("app.py", [
 # 4. token out of the log
 ('''        print(f"{self.address_string()} {self.command} {urlparse(self.path).path} {a[1] if len(a) > 1 else ''}",''',
  '''        p = re.sub(r"^/d/.*", "/d/…", urlparse(self.path).path)   # 12-21: a device link is a password
        print(f"{self.address_string()} {self.command} {p} {a[1] if len(a) > 1 else ''}",'''),
 # shared rule
 ('''            q = [it for it in q if it.get("by") in see or it["id"] in mine_ids]''',
  '''            q = [it for it in q if can_see(it, self.who())]'''),
 # 2. feeds Jason only
 ('''        if path == "/api/outbox":   # Paperless archive (NUC): what is waiting''',
  '''        if path in ("/api/outbox", "/api/memories", "/api/feedback") or path.startswith("/api/outbox/"):
            if self.who() not in mailq.JASON:   # 12-21 review: NUC/PC feeds read as Jason only
                return self.send(403, {"error": "Jason only"})
        if path == "/api/outbox":   # Paperless archive (NUC): what is waiting'''),
 ('''            it = next((x for x in load() if x["id"] == m[1]), None)
            f = FILES / f"{m[1]}.{it['ext']}" if it else None''',
  '''            it = next((x for x in load() if x["id"] == m[1] and can_see(x, self.who())), None)
            f = FILES / f"{m[1]}.{it['ext']}" if it else None'''),
 ('''        same = next((i for i in load() if i.get("sha") == sha), None)''',
  '''        same = next((i for i in load() if i.get("sha") == sha and can_see(i, self.who())), None)'''),
 ('''            it = next((x for x in q if x["id"] == str(req.get("id", ""))), None)
            if not it:
                return self.send(404, {"error": "not in the queue"})''',
  '''            it = next((x for x in q if x["id"] == str(req.get("id", "")) and can_see(x, email)), None)
            if not it:
                return self.send(404, {"error": "not in the queue"})'''),
 ('''        it = next((x for x in load() if x["id"] == str(req.get("id", ""))), None)
        if not it or it["status"] == "converting":''',
  '''        it = next((x for x in load() if x["id"] == str(req.get("id", "")) and can_see(x, email)), None)
        if not it or it["status"] == "converting":'''),
 ('''            post = next((x for x in load() if x["id"] == str(req.get("with", ""))), None)''',
  '''            post = next((x for x in load() if x["id"] == str(req.get("with", "")) and can_see(x, email)), None)'''),
 ('''            it = next((x for x in q if x["id"] == str(req.get("id", ""))), None)
            if not it:''',
  '''            it = next((x for x in q if x["id"] == str(req.get("id", "")) and can_see(x, email)), None)
            if not it:'''),
 ('''class H(BaseHTTPRequestHandler):''', '''SEE = {"Mom": {"Mom", "Zanetta"}, "Jason": {"Mom", "Jason", "Zanetta"}, "Zanetta": {"Mom", "Jason", "Zanetta"}}


def can_see(it, email):
    """12-21 review: who may see/print/delete a print-list item: same folders as Find, or it was shared with you."""
    me = NAMES.get(email or "", "")
    if it.get("by") in SEE.get(me, {me} if me else set()):
        return True
    addrs = shares.mine(email)
    return bool(find.db().execute(f"select 1 from shares where kind='item' and ref=? and to_email in "
                                  f"({','.join('?' * len(addrs))})", (it["id"], *addrs)).fetchone())


class H(BaseHTTPRequestHandler):'''),
])
edit("mailq.py", [('''        it = next((i for i in app.load() if i["id"] == sid), None)''',
                   '''        it = next((i for i in app.load() if i["id"] == sid and app.can_see(i, email)), None)''')])
edit("find.py", [
 ('''    m = re.fullmatch(r"/api/paper/(\\d{1,7})/print", path)
    if m:''', '''    m = re.fullmatch(r"/api/paper/(\\d{1,7})/(print|feedback)", path)
    if m and not may_open(db(), int(m[1]), who):   # 12-21 review: your folders only
        h.send(404, {"error": "That paper is gone."})
        return True
    m = re.fullmatch(r"/api/paper/(\\d{1,7})/print", path)
    if m:'''),
 ('''        return bool(c.execute("select 1 from shares where kind='paper' and ref=? and to_email=?",
                              (str(fid), email)).fetchone())''',
  '''        addrs = __import__("shares").mine(email)   # Jason has two addresses
        return bool(c.execute(f"select 1 from shares where kind='paper' and ref=? and to_email in ({','.join('?' * len(addrs))})",
                              (str(fid), *addrs)).fetchone())'''),
])
edit("visits.py", [
 ('''    h.send(200, [{"file_id": r["file_id"], "page": r["page"], "appt": r["appt"], "kind": r["kind"],''',
  '''    c = db()
    rows = [r for r in rows if find.may_open(c, r["file_id"], email)]   # 12-21 review: your folders only
    h.send(200, [{"file_id": r["file_id"], "page": r["page"], "appt": r["appt"], "kind": r["kind"],'''),
 ('''    c = db()
    if not c.execute("select 1 from details where file_id=? and page=? and kind='appointment' and value=?",''',
  '''    c = db()
    if not find.may_open(c, fid, email) or not c.execute("select 1 from details where file_id=? and page=? and kind='appointment' and value=?",'''),
])
edit("shares.py", [
 ('''        row = db().execute("select title from files where id=?", (int(ref),)).fetchone() if ref.isdigit() else None''',
  '''        ok = re.fullmatch(r"\\d{1,7}", ref) and find.may_open(db(), int(ref), email)   # 12-21 review
        row = db().execute("select title from files where id=?", (int(ref),)).fetchone() if ok else None'''),
 ('''        it = next((i for i in app.load() if i["id"] == ref), None) if re.fullmatch(r"[0-9a-f]{16}", ref) else None''',
  '''        it = next((i for i in app.load() if i["id"] == ref and app.can_see(i, email)), None) if re.fullmatch(r"[0-9a-f]{16}", ref) else None'''),
])
print("patched")
# 12-21 follow-up (commit review caught it): the feedback pair above was skipped because the print/delete pair's
# replacement text already existed. Fix inside H.feedback only.
p = Path("app.py"); s = p.read_text(); i = s.index("    def feedback(self, email)"); j = s.index("\n    def ", i + 10)
a = 'it = next((x for x in q if x["id"] == str(req.get("id", ""))), None)'
if a in s[i:j]:
    s = s[:i] + s[i:j].replace(a, 'it = next((x for x in q if x["id"] == str(req.get("id", "")) and can_see(x, email)), None)') + s[j:]
    p.write_text(s)
print("feedback route checked")
