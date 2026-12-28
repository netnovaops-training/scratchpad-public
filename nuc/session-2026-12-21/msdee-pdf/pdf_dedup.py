"""Library PDF dedup (12-21, Jason: "dedup"). NUC. Read-only unless --apply.
Groups every PDF under ~/documents and /mnt/vault/drive by content. A copy whose bytes equal a shrunk file's ORIGINAL
(items.sha with status done) counts as the same file too: its shrunk twin is the keeper. Keeper rule (no guessing
between people): within each user's tree keep one copy (the shrunk one if any, else the shortest path, then oldest);
copies in different users' trees (documents/<user>/...) are left alone, since each person sees only their own folder.
--apply moves the extra copies to ~/shrink-trash/<date>-dedup/<same path> (14-day purge cron), never deletes.
Report: ~/shrink/dedup-<date>.tsv (action, sha, path)."""
import datetime, hashlib, os, shutil, sqlite3, sys
from collections import defaultdict
from pathlib import Path
HOME = Path("/home/user"); ROOTS = [HOME / "documents", Path("/mnt/vault/drive")]
DAY = datetime.date.today().isoformat()
TRASH = HOME / "shrink-trash" / f"{DAY}-dedup"
db = sqlite3.connect(HOME / "shrink" / "state.db")
done = {sha: p for sha, p in db.execute("select sha, path from items where status='done'")}
def h(p):
    x = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): x.update(b)
    return x.hexdigest()
def rank(p):
    """Which copy to keep (Jason's filing wins over loose copies; fixed 12-21 after the first dry run kept loose ones)."""
    s = str(p)
    if "/All-Documents/PDF/" in s or "/All-Documents/Books/" in s: return 0
    if "/All-Documents/" in s: return 1
    if "/my-books/" in s: return 2
    return 3
def owner(p):
    s = str(p)
    if "/All-Documents/Robin/" in s or "/library/" in s or "shelf" in s:   # Robin's share + shelf folders: never moved
        return "keep-as-is:" + s
    if s.startswith(str(HOME / "documents") + "/"):
        return "documents/" + Path(s).relative_to(HOME / "documents").parts[0]
    return "vault/" + Path(s).relative_to("/mnt/vault/drive").parts[0]
groups = defaultdict(list)
for root in ROOTS:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if not d.startswith((".", "#recycle", "@eaDir"))]
        for f in fn:
            if f.lower().endswith(".pdf"):
                p = Path(dp) / f
                if p.is_symlink() or not p.is_file(): continue
                s = h(p)
                key = h(done[s]) if s in done and Path(done[s]).is_file() else s   # old-bytes copy -> its shrunk twin
                groups[(key, owner(p))].append(p)
rows, moved, freed = [], 0, 0
for (key, own), ps in groups.items():
    if len(ps) < 2: continue
    ps.sort(key=lambda p: (rank(p), h(p) != key, len(str(p)), p.stat().st_mtime))
    rows.append(("keep", key, str(ps[0])))
    for p in ps[1:]:
        rows.append(("move", key, str(p))); freed += p.stat().st_size
        if "--apply" in sys.argv:
            dest = TRASH / str(p).lstrip("/"); dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists(): continue
            shutil.move(str(p), dest); moved += 1
out = HOME / "shrink" / f"dedup-{DAY}.tsv"
out.write_text("".join(f"{a}\t{k[:12]}\t{p}\n" for a, k, p in rows))
print(f"groups {sum(1 for r in rows if r[0]=='keep')} extra copies {sum(1 for r in rows if r[0]=='move')} "
      f"{freed/1e9:.2f} GB; moved {moved}; report {out}")
