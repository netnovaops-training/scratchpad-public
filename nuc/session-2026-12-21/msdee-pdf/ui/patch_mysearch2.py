"""12-21 follow-up: per-person searches in their own small DB (/data/searches.db). The papers DB is locked by the
indexer during long runs ("database is locked" on CREATE TABLE), which broke /api/find/usual."""
from pathlib import Path
p = Path("find.py"); s = p.read_text()
def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (a[:60], s.count(a)); s = s.replace(a, b)
rep('''def usual(who):''', '''def sdb():
    """App-owned DB for each person's usual searches (never the indexer's papers DB)."""
    c = sqlite3.connect("/data/searches.db", timeout=5); c.execute(MYQ)
    return c


def usual(who):''')
rep('''    c = db(); c.execute(MYQ)
    return [r[0] for r in c.execute("select query from my_searches''', '''    c = sdb()
    return [r[0] for r in c.execute("select query from my_searches''')
rep('''            c = db()
            c.execute(MYQ)
            c.execute("insert into my_searches''', '''            c = sdb()
            c.execute("insert into my_searches''')
rep('''        c = db()
        c.execute(MYQ)
        c.execute("update my_searches''', '''        c = sdb()
        c.execute("update my_searches''')
p.write_text(s); print("ok")
