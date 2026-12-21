"""Read-only search of a copy of the Kavita DB (/tmp/kv.db on the NUC): autism books, plant catalogs/magazines, biggest page counts."""
import re, sqlite3
c = sqlite3.connect("file:/tmp/kv.db?mode=ro", uri=True)
rows = list(c.execute(
    "select s.Name, s.Pages, s.FolderPath, l.Name, coalesce(m.Summary,'') from Series s "
    "join Library l on l.Id=s.LibraryId left join SeriesMetadata m on m.SeriesId=s.Id"))
rows.sort(key=lambda r: -r[1])
def line(n, p, f, l):
    return f"{p:6} | {l[:6]} | {n[:70]} | {f.replace('/books/', '')[:70]}"
def show(title, pat):
    print("==", title)
    for n, p, f, l, sm in rows:
        if re.search(pat, f"{n} {f} {sm}", re.I):
            print(line(n, p, f, l))
show("autism", r"autis|asperger|neurodiver|neurotyp|sensory|meltdown|adhd")
show("plants / catalogs / magazines", r"catalog|magazine|seed|garden|plant|nursery|horticult|botan|bulb|orchid|flower|vegetable|perennial")
print("== biggest 25")
for n, p, f, l, sm in rows[:25]:
    print(line(n, p, f, l))
