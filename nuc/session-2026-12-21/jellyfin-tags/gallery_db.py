"""gallery_db.py (2026-12-22): storage + file moves for the photo gallery (ticket P2-UI-best-shots..., "Photo gallery").

Tables (M:\\photo-convert\\gallery.db, WAL):
- photo: one row per photo, key sha (SHA-256 of bytes). Catalog columns come from gallery_catalog.py and may be
  rebuilt at any time; `state` (library | safe | dismissed | emptied), `del_path` and `kept` belong to Jason and are never
  overwritten by a rebuild.
- decision: append-only log (ts, sha, rel, action, detail). Also mirrored to gallery-decisions.csv.
Moves (Dismiss / Restore) reuse nsfw_move.move_verified: copy, SHA-256 equal, then remove the source (+ .xmp).
Deletion folder: \\\\192.168.1.68\\home\\Photos-deletion\\<same sub-path> -- OUTSIDE the Photos share, so Jellyfin and
the libraries no longer see a dismissed photo, and NOT the NAS #recycle (DSM empties that Mon + Thu 00:00).
"Empty for good" (empty_for_good) is the only place a photo file is deleted; Jason triggers it from the page.
Env overrides for tests (never used on real photos by the AFK run): GALLERY_DB, GALLERY_ROOT, GALLERY_DEL.
"""
import csv, os, sqlite3, threading, time

import nsfw_move

DB = os.environ.get("GALLERY_DB", r"M:\photo-convert\gallery.db")
ROOT = os.environ.get("GALLERY_ROOT", r"\\192.168.1.68\home\Photos")
DEL = os.environ.get("GALLERY_DEL", r"\\192.168.1.68\home\Photos-deletion")
LOG = os.path.splitext(DB)[0] + "-decisions.csv"
THUMBS = os.environ.get("GALLERY_THUMBS", r"M:\photo-convert\gallery-thumbs")
LOCK = threading.Lock()
CATALOG = ["rel", "dhash", "px", "size", "mtime", "names", "unknown", "tags", "sharp", "set_id", "set_group",
           "set_keep", "letter", "score", "subject", "taken", "reasons"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS photo (
  sha TEXT PRIMARY KEY, rel TEXT NOT NULL, dhash TEXT, px INTEGER, size INTEGER, mtime REAL,
  names TEXT NOT NULL DEFAULT '', unknown INTEGER NOT NULL DEFAULT 0, tags TEXT NOT NULL DEFAULT '', sharp REAL,
  set_id INTEGER, set_group TEXT, set_keep INTEGER NOT NULL DEFAULT 0,
  letter TEXT, score INTEGER, subject TEXT,
  state TEXT NOT NULL DEFAULT 'library' CHECK (state IN ('library','safe','dismissed','emptied')),
  kept INTEGER NOT NULL DEFAULT 0, del_path TEXT, updated REAL, taken REAL, reasons TEXT NOT NULL DEFAULT '',
  why_dismissed TEXT);
CREATE INDEX IF NOT EXISTS photo_set ON photo(set_id);
CREATE INDEX IF NOT EXISTS photo_state ON photo(state);
CREATE TABLE IF NOT EXISTS decision (ts REAL NOT NULL, sha TEXT NOT NULL, rel TEXT, action TEXT NOT NULL, detail TEXT);
"""


def connect(path=None):
    con = sqlite3.connect(path or DB, timeout=30, check_same_thread=False, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(photo)")}
    for col, decl in (("taken", "REAL"), ("reasons", "TEXT NOT NULL DEFAULT ''"), ("why_dismissed", "TEXT")):
        if col not in cols:                     # columns added 12-22 after the first gallery.db was made
            con.execute(f"ALTER TABLE photo ADD COLUMN {col} {decl}")
    return con


def upsert_catalog(con, rows):
    cols = ", ".join(CATALOG)
    upd = ", ".join(f"{c}=excluded.{c}" for c in CATALOG)
    con.execute("BEGIN")
    con.executemany(f"INSERT INTO photo(sha, {cols}) VALUES (?{', ?' * len(CATALOG)}) "
                    f"ON CONFLICT(sha) DO UPDATE SET {upd}",
                    [(r["sha"], *[r.get(c) for c in CATALOG]) for r in rows])
    con.execute("COMMIT")


def log(con, sha, rel, action, detail=""):
    con.execute("INSERT INTO decision VALUES (?,?,?,?,?)", (time.time(), sha, rel, action, detail))
    new = not os.path.exists(LOG)
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "sha256", "rel", "action", "detail"])
        w.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), sha, rel, action, detail])


def src_path(row):
    if row["state"] == "dismissed" and row["del_path"]:
        return row["del_path"]
    return os.path.join(ROOT, row["rel"].replace("/", os.sep))


def act(con, sha, action, reason="page"):
    """keep | safe | dismiss | restore for one photo. Returns (ok, message). Never deletes a file."""
    with LOCK:
        row = con.execute("SELECT * FROM photo WHERE sha=?", (sha,)).fetchone()
        if not row:
            return False, "unknown photo"
        rel = row["rel"]
        if action == "keep":
            if row["state"] == "dismissed":
                return False, "dismissed: restore it first"
            con.execute("UPDATE photo SET kept=1, updated=? WHERE sha=?", (time.time(), sha))
        elif action == "safe":
            if row["state"] == "dismissed":
                return False, "dismissed: restore it first"
            con.execute("UPDATE photo SET state='safe', kept=1, updated=? WHERE sha=?", (time.time(), sha))
        elif action == "dismiss":
            if row["state"] == "safe":
                return False, "Safe photos are never dismissed"
            if row["state"] != "library":
                return False, f"already {row['state']}"
            src = src_path(row)
            if not os.path.isfile(src):
                return False, "file not found (moved or renamed since the catalog was built)"
            dest = nsfw_move.move_verified(src, os.path.join(DEL, os.path.dirname(rel.replace("/", os.sep))))
            con.execute("UPDATE photo SET state='dismissed', kept=0, del_path=?, why_dismissed=?, updated=? WHERE sha=?",
                        (dest, reason, time.time(), sha))
        elif action == "restore":
            if row["state"] != "dismissed" or not row["del_path"]:
                return False, "not in the deletion folder"
            back = os.path.join(ROOT, rel.replace("/", os.sep))
            if os.path.exists(back):
                return False, "a file already sits at the original place"
            dest = nsfw_move.move_verified(row["del_path"], os.path.dirname(back))
            newrel = os.path.relpath(dest, ROOT).replace(os.sep, "/")
            con.execute("UPDATE photo SET state='library', rel=?, del_path=NULL, updated=? WHERE sha=?",
                        (newrel, time.time(), sha))
        else:
            return False, "unknown action"
        log(con, sha, rel, action, reason)
        return True, action


def trash_totals(con):
    n, size = con.execute("SELECT COUNT(*), COALESCE(SUM(size),0) FROM photo WHERE state='dismissed'").fetchone()
    return n, size


def empty_for_good(con, expect_n):
    """Delete every dismissed file for good. expect_n = the count Jason saw on the confirm screen; if the folder
    changed since (another tab), nothing is deleted. Returns (deleted, failed)."""
    with LOCK:
        rows = con.execute("SELECT sha, rel, del_path FROM photo WHERE state='dismissed'").fetchall()
        if len(rows) != expect_n:
            return 0, -1
        done = failed = 0
        for r in rows:
            try:
                if r["del_path"] and os.path.exists(r["del_path"]):
                    os.remove(r["del_path"])
                if r["del_path"] and os.path.exists(r["del_path"] + ".xmp"):
                    os.remove(r["del_path"] + ".xmp")
                # 12-22 security review: a photo deleted for good must not live on as a cached thumbnail
                for size in ("400", "1800"):
                    t = os.path.join(THUMBS, size, r["sha"][:2], r["sha"] + ".webp")
                    if os.path.exists(t):
                        os.remove(t)
                con.execute("UPDATE photo SET state='emptied', updated=? WHERE sha=?", (time.time(), r["sha"]))
                log(con, r["sha"], r["rel"], "emptied", "Empty for good")
                done += 1
            except OSError as e:
                failed += 1
                log(con, r["sha"], r["rel"], "empty-failed", type(e).__name__)
        return done, failed
