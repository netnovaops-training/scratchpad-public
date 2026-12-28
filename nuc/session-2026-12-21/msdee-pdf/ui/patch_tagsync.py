"""patch_tagsync.py (2026-12-21, Jason: "tag them under me in paperless or allow some way to transfer tagging ... in my
folder to help Hermes and maybe use a DB"). Every 2-minute loop the indexer already lists all Paperless documents;
now it also copies each document's tag NAMES into papers.db (table doc_tags) and moves the paper to the folder its
folder:<who> tag says. So retagging in Paperless = the paper changes folder in Find within 2 minutes, and the Ask
box / Hermes can read the tags from the same DB. va_to_paperless.py also adds the plain "Jason" tag."""
import pathlib

p = pathlib.Path("pd_index.py")
s = p.read_text()
a = '''    while path:
        r = api(path)
        todo += [d for d in r["results"] if d["id"] not in have]'''
b = '''    every = []
    while path:
        r = api(path)
        every += r["results"]
        todo += [d for d in r["results"] if d["id"] not in have]'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    # failed rows get one retry per loop'''
b = '''    sync_tags(c, [d for d in every if d["id"] in have])   # TAGSYNC-12-21
    # failed rows get one retry per loop'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''def once(c):'''
b = '''def sync_tags(c, docs):
    """Paperless tags -> papers.db doc_tags (names) and folders (folder:<who>). Only writes what changed."""
    c.execute("create table if not exists doc_tags(file_id integer, tag text, primary key(file_id, tag))")
    moved = 0
    for d in docs:
        folder_of(d)                                  # refreshes the tag-name cache when a new tag appears
        names = {TAGS.get(t, "") for t in d.get("tags") or []} - {""}
        old = {r[0] for r in c.execute("select tag from doc_tags where file_id=?", (d["id"],))}
        if names != old:
            c.execute("delete from doc_tags where file_id=?", (d["id"],))
            c.executemany("insert into doc_tags values(?,?)", [(d["id"], n) for n in names])
        f = folder_of(d)
        r = c.execute("select folder from folders where file_id=?", (d["id"],)).fetchone()
        if (r[0] if r else "mom") != f:
            c.execute("insert or replace into folders(file_id, folder) values(?,?)", (d["id"], f))
            moved += 1
    if moved:
        c.execute("delete from search_cache")
        print(f"tag sync: {moved} paper(s) changed folder", flush=True)
    c.commit()


def once(c):'''
assert s.count(a) == 1
s = s.replace(a, b)
p.write_text(s)

v = pathlib.Path("va_to_paperless.py")
t = v.read_text()
a = '''tags = None if DRY else [tag_id("folder:jason"), tag_id("VA claim")]'''
assert t.count(a) == 1
v.write_text(t.replace(a, '''tags = None if DRY else [tag_id("folder:jason"), tag_id("Jason"), tag_id("VA claim")]'''))
print("ok")
