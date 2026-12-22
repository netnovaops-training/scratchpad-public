"""12-21 AFK (Jason: "Casey will need /casey but will include all our information and mine will include Mom's"):
folders per paper. Mom sees mom; Jason sees mom + jason; Zanetta sees all three. Anything shared with you is always
yours to open. Folder = Paperless tag "folder:<name>" (no tag = mom), kept in table folders. Print list filtered the
same way by who added it. /jason and /casey open the same app (colours come from who you are). Idempotent."""
from pathlib import Path
def edit(path, pairs):
    p = Path(path); s = p.read_text()
    for a, b in pairs:
        if b in s: continue
        assert a in s, (path, a[:70]); s = s.replace(a, b, 1)
    p.write_text(s)
edit("find.py", [
    ('''def db():''', '''SEE = {"Mom": ("mom",), "Jason": ("mom", "jason"), "Zanetta": ("mom", "jason", "zanetta")}   # 12-21 folders
NAME = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason",
        "zanetta@msdee.local": "Zanetta"}


def folders_of(email):
    return SEE.get(NAME.get(email or "", ""), ("mom",))


def folder(c, fid):
    r = c.execute("select folder from folders where file_id=?", (fid,)).fetchone()
    return r[0] if r else "mom"


def may_open(c, fid, email):
    """Your folders, or a paper someone shared with you."""
    if folder(c, fid) in folders_of(email):
        return True
    try:
        return bool(c.execute("select 1 from shares where kind='paper' and ref=? and to_email=?",
                              (str(fid), email)).fetchone())
    except sqlite3.Error:
        return False


def db():'''),
    ('''    c.row_factory = sqlite3.Row
    return c
''', '''    c.row_factory = sqlite3.Row
    c.execute("create table if not exists folders(file_id integer primary key, folder text not null)")
    return c
'''),
    ('''def search(q):
    ws = words(q)''', '''def search(q, email=""):
    ws = words(q)
    see = folders_of(email)'''),
    ('''    key = " ".join(ws)
    row = c.execute("select result from search_cache where query=?", (key,)).fetchone()''',
     '''    key = " ".join(ws)
    ckey = ",".join(see) + "|" + key          # each folder set has its own cached answer
    row = c.execute("select result from search_cache where query=?", (ckey,)).fetchone()'''),
    ('''        if per_file.get(fid, 0) >= 3:        # at most 3 pages per paper; the paper view shows the rest
            continue''', '''        if per_file.get(fid, 0) >= 3:        # at most 3 pages per paper; the paper view shows the rest
            continue
        if folder(c, fid) not in see:        # 12-21: not this person's folders
            continue'''),
    ('''            related.append({"id": r[0], "why": r[1], "title": r[2]})''',
     '''            if folder(c, r[0]) in see:
                related.append({"id": r[0], "why": r[1], "title": r[2]})'''),
    ('''                related.append({"id": r[0], "why": f"same {r[1]}: {r[2]}", "title": r[3]})''',
     '''                if folder(c, r[0]) in see:
                    related.append({"id": r[0], "why": f"same {r[1]}: {r[2]}", "title": r[3]})'''),
    ('''        c.execute("insert or replace into search_cache(query, result) values(?,?)", (key, json.dumps(res)))''',
     '''        c.execute("insert or replace into search_cache(query, result) values(?,?)", (ckey, json.dumps(res)))'''),
    ('''def get(h, path):
    """Return True when handled. h = app Handler (already signed in)."""''',
     '''def get(h, path, email=""):
    """Return True when handled. h = app Handler (already signed in)."""
    if path in ("/jason", "/jason/", "/casey", "/casey/"):   # 12-21: same app; colours + folders come from who you are
        h.static("index.html")
        return True
    m = re.match(r"/api/paper/(\\d{1,7})", path)
    if m and not may_open(db(), int(m[1]), email):
        h.send(404, {"error": "gone"})
        return True'''),
    ('''        h.send(200, search(unquote_plus(m[1])) if m else {"results": []})''',
     '''        h.send(200, search(unquote_plus(m[1]), email) if m else {"results": []})'''),
])
edit("app.py", [('''        if find.get(self, path):   # /find, /api/find, /api/paper/... (12-21)''',
                 '''        if find.get(self, path, self.who()):   # /find, /api/find, /api/paper/..., folders per person (12-21)'''),
                ('''            return self.send(200, {"printer": printer(), "queue": q[:60]})''',
                 '''            me = NAMES.get(self.who(), "")   # 12-21 folders: Mom hers, Jason his + Mom's, Zanetta all
            see = {"Mom": {"Mom"}, "Jason": {"Mom", "Jason"}, "Zanetta": {"Mom", "Jason", "Zanetta"}}.get(me, {me})
            mine_ids = {r[0] for r in find.db().execute("select ref from shares where kind='item' and to_email=?",
                                                        (self.who(),))} if me else set()
            q = [it for it in q if it.get("by") in see or it["id"] in mine_ids]
            return self.send(200, {"printer": printer(), "queue": q[:60]})''')])
print("patched")
