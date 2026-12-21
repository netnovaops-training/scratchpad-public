"""find.py - Abyss step 3 "Find" (2026-11-24): a name/type/date index of Jason's read-only folders.

What it is (plan C:\\Users\\USER\\.claude\\plans\\functional-greeting-horizon.md, step 3):
  * Sources come from ABYSS_FIND = "name=/abs/path[!],..." (same name rule as the library roots). A trailing "!"
    marks a REMOTE source (the PC's SMB shares, the Pi's SFTP folder): it is "online" only while something is
    really mounted at that path (checked in /proc/self/mountinfo), so a sleeping PC shows "offline", never an error
    and never an empty folder that looks like "no files".
  * The index is SQLite FTS5 of path, name, kind, size and mtime only. File CONTENTS are never read here. It is
    rebuilt in a background thread every ABYSS_FIND_EVERY seconds (default 900) into a new file that replaces the
    old one atomically (os.replace), so a search never sees a half-built index. The file lives in ABYSS_FIND_DB
    (live: a docker named volume, outside /home/user, so Kopia never backs it up).
  * Bounded memory: the walk is a generator that feeds executemany in batches of 2000 through a bounded queue;
    SQLite's page cache is capped (16 MB) and temp data goes to disk. Entries per rebuild are capped
    (ABYSS_FIND_CAP, default 600000; the NAS Pictures share alone had 138,844 files on 2026-11-24).
  * A source that is offline, or whose walk stalls (a dead SMB/SFTP mount can block a syscall for minutes), keeps
    its rows from the previous index, flagged offline; its stuck walker thread is never started twice.
  * Serving (file bytes, thumbnails) is in app.py; resolve() here is the PATH-TRAVERSAL SAFE gate it uses.
    Only types Abyss can send are served: photos/videos the browser plays, PDFs, sounds. Everything else is
    findable but never served.

Verified in the sandbox (abyssfind-sb, 2026-11-24): test_abyss.py "step 3 find" checks and test_find_pw.py.
"""
import os
import queue
import re
import sqlite3
import stat
import threading
import time

ROOT_RE = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")
EVERY = int(os.environ.get("ABYSS_FIND_EVERY", "900"))
DB = os.environ.get("ABYSS_FIND_DB", "/index/find.db")
CAP = int(os.environ.get("ABYSS_FIND_CAP", "600000"))
STALL = int(os.environ.get("ABYSS_FIND_STALL", "90"))        # seconds with no new entry = the walk is stuck
PROBE_SECS = 3.0
PROBE_TTL = 30.0
PAGE = 60
BATCH = 2000

PHOTO = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".tif", ".tiff", ".bmp", ".dng", ".cr2",
         ".nef", ".arw", ".raw"}
VIDEO = {".mp4", ".m4v", ".webm", ".mov", ".mkv", ".avi", ".wmv", ".mpg", ".mpeg", ".3gp", ".mts", ".m2ts"}
DOC = {".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".xls", ".xlsx", ".ods", ".csv", ".ppt", ".pptx", ".odp",
       ".epub", ".pages", ".numbers", ".key"}
KINDS = ("photo", "video", "pdf", "document", "other")
# What Abyss can send (the browser must be able to show it): the exact MIME the browser gets.
SEND = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp",
        ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
        ".pdf": "application/pdf",
        ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav", ".ogg": "audio/ogg", ".opus": "audio/ogg",
        ".aac": "audio/aac", ".flac": "audio/flac"}
THUMBABLE = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}
SKIP_NAMES = {"system volume information", "node_modules", "__pycache__", "desktop.ini", "thumbs.db"}


def kind_of(name: str) -> str:
    ext = os.path.splitext(name)[1].lower()
    if ext in PHOTO:
        return "photo"
    if ext in VIDEO:
        return "video"
    if ext == ".pdf":
        return "pdf"
    if ext in DOC:
        return "document"
    return "other"


def hidden(name: str) -> bool:
    """Skipped while walking and refused when served: dot files/folders, Synology @eaDir/#recycle, Windows $RECYCLE.BIN
    and ~$ Office lock files, system folders, dependency caches."""
    return name.startswith((".", "@", "#", "$", "~$")) or name.casefold() in SKIP_NAMES


def parse_sources(raw: str) -> dict:
    """{name: {"path": real path, "remote": bool}} from "name=/path[!],...". Bad names or relative paths are
    dropped (fails closed: no source)."""
    out = {}
    for pair in (raw or "").split(","):
        name, _, path = pair.strip().partition("=")
        name, path = name.strip().lower(), path.strip()
        remote = path.endswith("!")
        path = path.rstrip("!").strip()
        if ROOT_RE.match(name) and path and os.path.isabs(path):
            out[name] = {"path": os.path.realpath(path), "remote": remote}
    return out


SOURCES = parse_sources(os.environ.get("ABYSS_FIND", ""))

_state_lock = threading.Lock()
_probe = {}                      # name -> (time, "online"/"offline")
_probe_busy = set()              # names with a probe thread still blocked
_walk_busy = set()               # names with a walker thread still blocked (a stalled mount)
_status = {"built_at": 0.0, "building": False, "secs": 0.0, "error": ""}


def _mountpoints() -> set:
    """Mount points visible in this container (/proc/self/mountinfo field 5, octal escapes decoded)."""
    out = set()
    try:
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            for line in f:
                p = line.split(" ")
                if len(p) > 4:
                    out.add(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), p[4]))
    except OSError:
        pass
    return out


def _probe_now(name: str) -> str:
    src = SOURCES[name]
    path = src["path"]
    if src["remote"] and path not in _mountpoints():
        return "offline"
    try:
        with os.scandir(path) as it:
            next(it, None)
        return "online"
    except OSError:
        return "offline"


def probe(name: str, fresh: bool = False) -> str:
    """"online" or "offline", answered within PROBE_SECS even when the mount hangs (the check runs in a thread;
    a thread that is still stuck from last time means offline, and no second one is started)."""
    now = time.time()
    with _state_lock:
        hit = _probe.get(name)
        if hit and not fresh and now - hit[0] < PROBE_TTL:
            return hit[1]
        if name in _probe_busy:
            return "offline"
        _probe_busy.add(name)
    box = {}

    def run():
        try:
            box["s"] = _probe_now(name)
        finally:
            with _state_lock:
                _probe_busy.discard(name)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(PROBE_SECS)
    state = box.get("s", "offline")
    with _state_lock:
        _probe[name] = (time.time(), state)
    return state


def _put(out: queue.Queue, item, stop: threading.Event) -> bool:
    """Put that gives up once the reader has stopped (a full queue must never pin the walker thread forever)."""
    while True:
        try:
            out.put(item, timeout=1)
            return True
        except queue.Full:
            if stop.is_set():
                return False


def _walk(name: str, base: str, out: queue.Queue, stop: threading.Event, budget: list) -> None:
    """Puts (src, rel path, name, dir, kind, size, mtime) rows on `out`, then None. Symlinks never followed."""
    todo = [base]
    try:
        while todo and not stop.is_set() and budget[0] > 0:
            d = todo.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    if stop.is_set() or budget[0] <= 0:
                        break
                    if hidden(e.name):
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append(e.path)
                            continue
                        if not e.is_file(follow_symlinks=False):
                            continue
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    budget[0] -= 1
                    rel = os.path.relpath(e.path, base).replace(os.sep, "/")
                    folder = rel.rpartition("/")[0]
                    if not _put(out, (name, rel, e.name, folder, kind_of(e.name), st.st_size, int(st.st_mtime)), stop):
                        return
    finally:
        _put(out, None, stop)


SCHEMA = """
CREATE TABLE files(id INTEGER PRIMARY KEY, src TEXT NOT NULL, path TEXT NOT NULL, name TEXT NOT NULL,
                   folder TEXT NOT NULL, kind TEXT NOT NULL, size INTEGER NOT NULL, mtime INTEGER NOT NULL);
CREATE TABLE sources(name TEXT PRIMARY KEY, state TEXT NOT NULL, count INTEGER NOT NULL, indexed_at REAL NOT NULL,
                     note TEXT NOT NULL);
CREATE VIRTUAL TABLE fts USING fts5(name, folder, content='files', content_rowid='id',
                                    tokenize='unicode61 remove_diacritics 2', prefix='2 3');
-- For the next build (Abyss Gallery, 2026-11-24 plan): tags per file, keyed by (src, path) because file ids change on
-- every rebuild. tag_source = who said it ("synology", "ai", "ai-nsfw", "jason"); score 0..1 (1 for a person's tag).
-- Find writes none yet; rebuild() carries every row whose file still exists into the new index, so tags survive.
CREATE TABLE tags(src TEXT NOT NULL, path TEXT NOT NULL, tag TEXT NOT NULL, tag_source TEXT NOT NULL,
                  score REAL NOT NULL DEFAULT 1.0, PRIMARY KEY (src, path, tag, tag_source)) WITHOUT ROWID;
CREATE INDEX tags_tag ON tags(tag);
"""


def _connect_build(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA cache_size=-16000")        # 16 MB page cache at most
    db.execute("PRAGMA temp_store=FILE")
    return db


def _index_source(db, name: str, old_ok: bool, budget: list) -> tuple:
    """Index one source into db. Returns (state, count, note). Offline or stalled = keep last index's rows."""
    base = SOURCES[name]["path"]
    if name in _walk_busy:
        state, note = "offline", "last walk still stuck"
    else:
        state, note = probe(name, fresh=True), ""
    if state == "online":
        q, stop = queue.Queue(maxsize=BATCH * 2), threading.Event()

        def run():
            try:
                _walk(name, base, q, stop, budget)
            finally:
                with _state_lock:
                    _walk_busy.discard(name)

        with _state_lock:
            _walk_busy.add(name)
        threading.Thread(target=run, daemon=True).start()
        rows, n, stalled = [], 0, False
        while True:
            try:
                r = q.get(timeout=STALL)
            except queue.Empty:
                stalled = True
                break
            if r is None:
                break
            rows.append(r)
            if len(rows) >= BATCH:
                db.executemany("INSERT INTO files(src,path,name,folder,kind,size,mtime) VALUES (?,?,?,?,?,?,?)", rows)
                n += len(rows)
                rows = []
        stop.set()
        # Sandbox 2026-11-24: the NAS went down DURING a walk ("Host is down" on every scandir after 35,014 of 138,844
        # files) and the walk "finished" with a partial list. So the source is probed again after the walk: offline
        # now = the walk is not trusted and the last full index is kept, like a stall.
        if not stalled and probe(name, fresh=True) == "online":
            if rows:
                db.executemany("INSERT INTO files(src,path,name,folder,kind,size,mtime) VALUES (?,?,?,?,?,?,?)", rows)
                n += len(rows)
            return "online", n, ("capped" if budget[0] <= 0 else "")
        db.execute("DELETE FROM files WHERE src=?", (name,))      # half a walk is worse than the last full one
        state, note = "offline", ("walk stalled" if stalled else "went offline during the walk")
    n = 0
    if old_ok:
        db.execute("INSERT INTO files(src,path,name,folder,kind,size,mtime) "
                   "SELECT src,path,name,folder,kind,size,mtime FROM old.files WHERE src=?", (name,))
        n = db.execute("SELECT count(*) FROM files WHERE src=?", (name,)).fetchone()[0]
        if n:
            note = (note + "; " if note else "") + "showing the last index"
    return state, n, note


def rebuild() -> dict:
    """Build a fresh index next to the old one and swap it in atomically. Never raises (logs the error type)."""
    if not SOURCES:
        return {}
    with _state_lock:
        if _status["building"]:
            return {}
        _status["building"] = True
    t0, tmp = time.time(), DB + ".new"
    out = {}
    try:
        os.makedirs(os.path.dirname(DB), exist_ok=True)
        if os.path.exists(tmp):
            os.remove(tmp)
        db = _connect_build(tmp)
        try:
            db.executescript(SCHEMA)
            old_ok = False
            if os.path.exists(DB):
                try:
                    db.execute("ATTACH DATABASE ? AS old", (DB,))
                    db.execute("SELECT 1 FROM old.files LIMIT 1")
                    old_ok = True
                except sqlite3.Error:
                    old_ok = False
            budget = [CAP]
            for name in SOURCES:
                state, n, note = _index_source(db, name, old_ok, budget)
                db.execute("INSERT INTO sources VALUES (?,?,?,?,?)", (name, state, n, time.time(), note))
                out[name] = state
            db.execute("CREATE INDEX files_src_path ON files(src, path)")
            db.commit()
            if old_ok:
                try:                                         # tags survive a rebuild while their file exists
                    db.execute("INSERT OR IGNORE INTO tags SELECT t.src, t.path, t.tag, t.tag_source, t.score "
                               "FROM old.tags t WHERE EXISTS (SELECT 1 FROM files f WHERE f.src = t.src AND f.path = t.path)")
                except sqlite3.OperationalError:              # an index made before the tags table existed
                    pass
                db.commit()
                db.execute("DETACH DATABASE old")
            db.execute("INSERT INTO fts(fts) VALUES('rebuild')")
            db.execute("CREATE INDEX files_mtime ON files(mtime)")
            db.commit()
        finally:
            db.close()
        os.replace(tmp, DB)
        _status.update(built_at=time.time(), secs=round(time.time() - t0, 1), error="")
        print("abyss find: index rebuilt in %.1fs (%s)" % (time.time() - t0,
              ", ".join("%s %s" % kv for kv in out.items())), flush=True)
    except Exception as e:                                   # keep the old index; say why once
        _status["error"] = type(e).__name__
        print("abyss find: rebuild failed:", type(e).__name__, flush=True)
    finally:
        with _state_lock:
            _status["building"] = False
    return out


def _fts_query(q: str) -> str:
    """Each word becomes a quoted prefix term, all must match (AND). Quotes inside a word cannot occur: \\w only."""
    words = re.findall(r"\w+", q.casefold())[:8]
    return " ".join('"%s"*' % w for w in words)


def _day(s: str, end: bool = False):
    if not s or not re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return None
    try:
        t = time.mktime(time.strptime(s, "%Y-%m-%d"))
    except (ValueError, OverflowError):
        return None
    return int(t + (86400 if end else 0))


def search(q: str = "", kind: str = "", src: str = "", day_from: str = "", day_to: str = "", offset: int = 0,
           max_bytes: int = 0) -> dict:
    """{sources, total, offset, items} newest first. Items from an offline source carry offline=True."""
    states = {n: probe(n) for n in SOURCES}
    res = {"sources": [], "total": 0, "offset": offset, "items": [], "indexed_at": _status["built_at"],
           "building": _status["building"]}
    if not os.path.exists(DB):
        res["sources"] = [{"name": n, "state": states[n], "count": 0} for n in SOURCES]
        res["note"] = "The index is being built. Try again in a minute."
        return res
    db = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    try:
        counts = {r[0]: (r[1], r[2]) for r in db.execute("SELECT name, count, note FROM sources")}
        res["sources"] = [{"name": n, "state": states[n], "count": counts.get(n, (0, ""))[0],
                           "note": counts.get(n, (0, ""))[1]} for n in SOURCES]
        where, args = [], []
        # T1016 (2026-11-24): From after To matched nothing (Jason's phone: From 11/24, To 11/23). Swap them here too
        # (the page already swaps); the answer says which days were used.
        if day_from and day_to and day_from > day_to:
            day_from, day_to = day_to, day_from
            res["swapped"] = True
        lo, hi = _day(day_from), _day(day_to, end=True)
        if lo is not None:
            where.append("f.mtime >= ?")
            args.append(lo)
        if hi is not None:
            where.append("f.mtime < ?")
            args.append(hi)
        frm = "files f"
        if q.strip():
            fq = _fts_query(q)
            if not fq:
                return res
            frm = "fts JOIN files f ON f.id = fts.rowid"
            where.insert(0, "fts MATCH ?")
            args.insert(0, fq)
        # T1016: counts per chip. kinds = matches per type with every filter but the type; srcs = per source with
        # every filter but the source. Two GROUP BY reads of the same index (bounded by CAP rows), no file touched.
        def _grouped(col, w_extra, a_extra):
            wh = where + w_extra
            ww = (" WHERE " + " AND ".join(wh)) if wh else ""
            return {r[0]: r[1] for r in db.execute("SELECT f.%s, count(*) FROM %s%s GROUP BY f.%s" % (col, frm, ww, col),
                                                      args + a_extra)}
        res["kinds"] = _grouped("kind", ["f.src = ?"] if src in SOURCES else [], [src] if src in SOURCES else [])
        res["srcs"] = _grouped("src", ["f.kind = ?"] if kind in KINDS else [], [kind] if kind in KINDS else [])
        if kind in KINDS:
            where.append("f.kind = ?")
            args.append(kind)
        if src in SOURCES:
            where.append("f.src = ?")
            args.append(src)
        w = (" WHERE " + " AND ".join(where)) if where else ""
        res["total"] = db.execute("SELECT count(*) FROM " + frm + w, args).fetchone()[0]
        rows = db.execute("SELECT f.src, f.path, f.name, f.kind, f.size, f.mtime FROM " + frm + w
                          + " ORDER BY f.mtime DESC LIMIT ? OFFSET ?", args + [PAGE, offset]).fetchall()
    except sqlite3.Error as e:
        print("abyss find: search failed:", type(e).__name__, flush=True)
        res["note"] = "Search failed. Try other words."
        return res
    finally:
        db.close()
    for s, path, name, k, size, mtime in rows:
        ext = os.path.splitext(name)[1].lower()
        res["items"].append({"src": s, "path": path, "name": name, "kind": k, "size": size, "mtime": mtime,
                             "sendable": ext in SEND, "thumb": ext in THUMBABLE,
                             "too_big": bool(max_bytes) and size > max_bytes, "offline": states.get(s) != "online"})
    return res


def resolve(src: str, rel: str, max_bytes: int, thumb: bool = False):
    """(real path, mime, size) of one sendable file, or (None, http code, reason). PATH-TRAVERSAL SAFE: no "..",
    no absolute path, no backslash/NUL, no hidden part; resolved with realpath (symlinks too) and it must stay
    inside the source's real path; only sendable types; a regular file; the size cap; the source must be online."""
    s = SOURCES.get(src or "")
    if not s:
        return None, 404, "no such source"
    if not rel or len(rel) > 1024 or "\x00" in rel or rel.startswith("/") or "\\" in rel:
        return None, 400, "bad path"
    parts = rel.split("/")
    if any(p in ("", ".", "..") or hidden(p) for p in parts):
        return None, 400, "bad path"
    ext = os.path.splitext(parts[-1])[1].lower()
    if ext not in SEND or (thumb and ext not in THUMBABLE):
        return None, 415, "Abyss can send photos, videos, sounds and PDFs only."
    if probe(src) != "online":
        return None, 503, "%s is offline." % src
    base = s["path"]
    full = os.path.realpath(os.path.join(base, *parts))
    try:
        if os.path.commonpath([base, full]) != base or full == base:
            return None, 400, "bad path"
    except ValueError:
        return None, 400, "bad path"
    rparts = os.path.relpath(full, base).split(os.sep)
    if any(hidden(p) for p in rparts):                                   # a symlink into a hidden folder
        return None, 400, "bad path"
    fext = os.path.splitext(full)[1].lower()
    if fext not in SEND:                                                 # a symlink to another type
        return None, 415, "Abyss can send photos, videos, sounds and PDFs only."
    try:
        st = os.stat(full)
    except OSError:
        return None, 404, "not found"
    if not stat.S_ISREG(st.st_mode):
        return None, 404, "not found"
    if st.st_size > max_bytes:
        return None, 413, "Too big: %d MB at most." % (max_bytes // 1048576)
    return full, SEND[fext], st.st_size


def loop_forever(stop_evt: threading.Event) -> None:
    """The background rebuild: first one a few seconds after start, then every EVERY seconds."""
    if stop_evt.wait(3):
        return
    while not stop_evt.is_set():
        rebuild()
        if stop_evt.wait(EVERY):
            return
