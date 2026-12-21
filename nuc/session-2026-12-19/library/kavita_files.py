"""Read-only: files (with page counts) inside chosen Kavita series folders, from the /tmp/kv.db copy on the NUC."""
import os, sqlite3
c = sqlite3.connect("file:/tmp/kv.db?mode=ro", uri=True)
q = ("select f.FilePath, f.Pages from MangaFile f join Chapter ch on ch.Id=f.ChapterId "
     "join Volume v on v.Id=ch.VolumeId join Series s on s.Id=v.SeriesId where s.FolderPath=? order by f.Pages desc")
for folder in ["/books/jason/Autism books", "/books/guest/Autism", "/books/guest/Garden guides", "/books/guest/Plant collections"]:
    rows = list(c.execute(q, (folder,)))
    print(f"== {folder.replace('/books/','')}  ({len(rows)} files, {sum(p for _, p in rows)} pages)")
    for path, pages in rows:
        print(f"{pages:5} | {os.path.relpath(path, folder)[:95]}")
