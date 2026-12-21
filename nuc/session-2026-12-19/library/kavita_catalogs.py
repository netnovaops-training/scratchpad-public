"""Read-only: any file in Kavita whose path looks like a catalog, magazine or plant/garden book, biggest first."""
import re, sqlite3
c = sqlite3.connect("file:/tmp/kv.db?mode=ro", uri=True)
pat = re.compile(r"catalog|magazine|seed|garden|plant|nursery|horticult|botan|bulb|orchid|flower|perennial|monrovia|proven.?winners|burpee|baker.?creek|johnny|gurney|park.?seed|autis|neurodiv|asperger", re.I)
for path, pages in c.execute("select FilePath, Pages from MangaFile order by Pages desc"):
    if pat.search(path):
        print(f"{pages:5} | {path.replace('/books/', '')[:110]}")
