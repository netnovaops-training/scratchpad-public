"""12-21: usual searches per person (the shared list showed Casey's and Jason's searches on Mom's page)."""
from pathlib import Path
p = Path("find.py"); s = p.read_text()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:50]; s = s.replace(a, b)
rep('''def usual():
    c = db()
    return [r[0] for r in c.execute("select query from usual_searches where hidden=0 and opened>0 "
                                    "order by opened desc, last desc limit 6")]''',
'''MYQ = ("create table if not exists my_searches(who text not null, query text not null, opened int default 0, "
       "last text, hidden int default 0, primary key(who, query))")


def usual(who):
    """This person's own usual searches (12-21: the shared list showed everyone's searches on every page)."""
    c = db(); c.execute(MYQ)
    return [r[0] for r in c.execute("select query from my_searches where who=? and hidden=0 and opened>0 "
                                    "order by opened desc, last desc limit 6", (who or "",))]''')
rep("h.send(200, usual())", "h.send(200, usual(who))")
rep('''            c.execute("insert into usual_searches(query, opened, last) values(?,1,datetime('now')) on conflict(query) "
                      "do update set opened=opened+1, last=datetime('now')", (q,))''',
'''            c.execute(MYQ)
            c.execute("insert into my_searches(who, query, opened, last) values(?,?,1,datetime('now')) "
                      "on conflict(who, query) do update set opened=opened+1, last=datetime('now')", (who or "", q))''')
rep('''        c.execute("update usual_searches set hidden=1 where query=?", (" ".join(words(str(body.get("q", "")))),))''',
'''        c.execute(MYQ)
        c.execute("update my_searches set hidden=1 where who=? and query=?", (who or "", " ".join(words(str(body.get("q", ""))))))''')
p.write_text(s); print("ok")
