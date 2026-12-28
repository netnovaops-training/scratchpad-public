"""patch_lockfix.py (2026-12-21): "database is locked" in the Ask bridge during --reshrink. Cause: page_text() wrote
(opening the write lock) and THEN thumbs() ran for seconds-minutes before commit. Now pictures first, then the quick
writes, then commit at once (index_doc and reshrink)."""
import pathlib
p = pathlib.Path("pd_index.py")
s = p.read_text()
a = '''    n = page_text(c, did, opt)
    thumbs(opt, folder, n)
'''
assert s.count(a) == 1
s = s.replace(a, '''    thumbs(opt, folder, 0)                   # LOCKFIX-12-21: slow pictures before any write
    n = page_text(c, did, opt)
''')
a = '''        n = page_text(c, did, opt)
        thumbs(opt, orig.parent, n)
'''
assert s.count(a) == 1
s = s.replace(a, '''        thumbs(opt, orig.parent, 0)          # LOCKFIX-12-21
        n = page_text(c, did, opt)
''')
p.write_text(s)
print("ok")
