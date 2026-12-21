"""Skip duplicates BEFORE upload (P2-API-novashare-skip-duplicates-before-upload-quick, design approved 2026-12-17).

Before: the server only knew a file was a duplicate after the whole upload, and only inside one folder (app.place).
Jason, 12-17: "detect after a few seconds with its metadata that the file has already been uploaded ... hash the
first, middle and last ... so we don't waste resources". Now:
  - Every file place() files (or finds as a duplicate) is recorded here: its full sha256 and a SAMPLE fingerprint.
  - The phone computes the same numbers BEFORE sending and asks POST /dupe/check.
SAMPLE fingerprint (must match sending.js `sampleFp` byte for byte): sha256( str(size) + "|" + data ), where data is
the whole file when size <= 3 MiB, else 1 MiB at the start + 1 MiB at the middle ((size - 1 MiB) // 2) + the last MiB.
Exact vs likely: files up to 64 MiB also send their full sha256 (cheap on a phone): a full match = "exact", skipped.
Bigger files send the sample only: a match = "likely"; the phone ASKS (default Skip after 10 s; Jason 12-17), because
an edited file of the same size can share all three samples.
Who sees what: the file NAME and date go back only to PRIVATE_OK people (Jason + one); others get a bare "exact" /
"likely". A file in a private place (/srv/media/private, any /pending/) never matches for someone outside PRIVATE_OK,
so nobody can probe the private library. 20 checks per minute per person (each check holds up to 50 files).
A recorded path that is gone (deleted by hand) no longer matches and its row is dropped; Paperless's consume folder
is the exception (Paperless deletes files it has taken in, which is exactly when they ARE in the library).
OUTCOME: test_dupes.py (fingerprint, record, check, privacy, rate limit, stale rows) + queue_browser_test.py.
"""
import hashlib
import os
import pathlib
import sqlite3
import threading
import time
from contextlib import closing

S = 1 << 20                      # one sample = 1 MiB
SMALL = 64 << 20                 # up to this size the phone also sends the full sha256
_LOCK = threading.Lock()
_READY: set = set()
_RATE: dict = {}                 # email -> [window_start, count]
PER_MIN = 20
PRIVATE_PREFIXES = tuple(x for x in os.environ.get("INTAKE_PRIVATE_ROOTS", "/srv/media/private").split(",") if x)
CONSUME = os.environ.get("INTAKE_CONSUME_ROOT", "/srv/consume")
_SCHEMA = """
CREATE TABLE IF NOT EXISTS seen(
  path TEXT PRIMARY KEY,
  fp TEXT NOT NULL CHECK(length(fp) = 64),
  full TEXT CHECK(full IS NULL OR length(full) = 64),
  size INTEGER NOT NULL CHECK(size >= 0),
  filed_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS seen_fp ON seen(fp);
CREATE INDEX IF NOT EXISTS seen_full ON seen(full);
CREATE TABLE IF NOT EXISTS stat(k TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0);
"""


def db_path() -> pathlib.Path:
    """INTAKE_DUPES_DB, else dupes.db beside the resumable staging (same rule as devices.db)."""
    env = os.environ.get("INTAKE_DUPES_DB", "").strip()
    if env:
        return pathlib.Path(env)
    import resumable
    return resumable.STAGE / "dupes.db"


def _db() -> sqlite3.Connection:
    """Fresh autocommit connection; schema made once per path."""
    path = db_path()
    if str(path) not in _READY:
        with _LOCK:
            if str(path) not in _READY:
                path.parent.mkdir(parents=True, exist_ok=True)
                c = sqlite3.connect(path, timeout=5, isolation_level=None)
                c.execute("PRAGMA journal_mode=WAL")
                c.executescript(_SCHEMA)
                c.close()
                os.chmod(path, 0o600)
                _READY.add(str(path))
    c = sqlite3.connect(path, timeout=5, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=5000")
    return c


def sample_fp(path: pathlib.Path, size: int | None = None) -> str:
    """The sample fingerprint of a file on disk (see the module note for the exact bytes)."""
    size = path.stat().st_size if size is None else size
    h = hashlib.sha256(f"{size}|".encode())
    with path.open("rb") as f:
        if size <= 3 * S:
            for chunk in iter(lambda: f.read(S), b""):
                h.update(chunk)
        else:
            for off in (0, (size - S) // 2, size - S):
                f.seek(off)
                h.update(f.read(S))
    return h.hexdigest()


def prepare(path: pathlib.Path) -> tuple | None:
    """(size, sample fp) of the upload BEFORE it is filed: Paperless deletes what it takes in from the consume folder,
    so reading the filed copy afterwards would miss every document. None if it cannot be read."""
    try:
        size = path.stat().st_size
        return size, sample_fp(path, size)
    except OSError:
        return None


def record(path: str | pathlib.Path, info: tuple | None, full: str | None) -> None:
    """Remember one library file (info from prepare()). Never raises: a failed note must not fail the filing."""
    if not info:
        return
    try:
        with closing(_db()) as c:
            c.execute("INSERT INTO seen(path, fp, full, size, filed_at) VALUES(?,?,?,?,?) ON CONFLICT(path) DO UPDATE "
                      "SET fp=excluded.fp, full=COALESCE(excluded.full, seen.full), size=excluded.size",
                      (str(path), info[1], full, info[0], int(time.time())))
    except (OSError, sqlite3.Error):
        pass


def _private(path: str) -> bool:
    return path.startswith(PRIVATE_PREFIXES) or "/pending/" in path or "/.pending/" in path


def _alive(path: str) -> bool:
    return path.startswith(CONSUME) or pathlib.Path(path).exists()


def allowed(email: str) -> bool:
    """20 checks a minute per person (in memory; a restart resets it, which is fine for a rate brake)."""
    now = time.time()
    with _LOCK:
        w = _RATE.get(email)
        if not w or now - w[0] >= 60:
            _RATE[email] = [now, 1]
            return True
        w[1] += 1
        return w[1] <= PER_MIN


def _hex64(x) -> str | None:
    x = str(x or "").strip().lower()
    return x if len(x) == 64 and all(ch in "0123456789abcdef" for ch in x) else None


def check(files: list, email: str, privileged: bool) -> list:
    """One answer per file: {"match": "exact" | "likely" | None, "name"?, "when"?}."""
    out = []
    with closing(_db()) as c:
        for f in files[:50]:
            ans: dict = {"match": None}
            try:
                size = int(f.get("size"))
            except (TypeError, ValueError, AttributeError):
                out.append(ans)
                continue
            fp, full = _hex64(f.get("fp")), _hex64(f.get("full"))
            rows = []
            if full:
                rows = [(r, "exact") for r in c.execute("SELECT * FROM seen WHERE full=? AND size=? ORDER BY filed_at DESC LIMIT 5", (full, size))]
            elif fp and size > SMALL:
                rows = [(r, "likely") for r in c.execute("SELECT * FROM seen WHERE fp=? AND size=? ORDER BY filed_at DESC LIMIT 5", (fp, size))]
            for r, kind in rows:
                if not privileged and _private(r["path"]):
                    continue
                if not _alive(r["path"]):
                    c.execute("DELETE FROM seen WHERE path=?", (r["path"],))
                    continue
                ans = {"match": kind}
                if privileged:
                    ans["name"] = pathlib.PurePosixPath(r["path"]).name
                    ans["when"] = time.strftime("%Y-%m-%d", time.localtime(r["filed_at"]))
                break
            out.append(ans)
    return out


def count_saved(n: int, nbytes: int) -> None:
    """The phone reports files it skipped (after the person agreed): counters for /healthz."""
    n, nbytes = max(0, min(int(n), 1000)), max(0, min(int(nbytes), 1 << 42))
    with closing(_db()) as c:
        for k, v in (("skipped", n), ("bytes_saved", nbytes)):
            c.execute("INSERT INTO stat(k, n) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET n = n + excluded.n", (k, v))


def stats() -> dict:
    """For /healthz: rows known, files skipped and bytes saved so far. Never raises."""
    try:
        with closing(_db()) as c:
            known = c.execute("SELECT COUNT(*) FROM seen").fetchone()[0]
            st = {r["k"]: r["n"] for r in c.execute("SELECT k, n FROM stat")}
        return {"known": known, "skipped": st.get("skipped", 0), "bytes_saved": st.get("bytes_saved", 0)}
    except (OSError, sqlite3.Error):
        return {"error": "dupes db not readable"}


# --- HTTP ---------------------------------------------------------------------------------------------------
from fastapi import APIRouter, Header, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

router = APIRouter()


@router.post("/dupe/check")
async def dupe_check(request: Request, x_auth_email: str | None = Header(default=None)):
    """Is any of these files already in a library? Writes need level full (gatekeeper), so only uploaders ask."""
    email = (x_auth_email or "").strip().lower()
    if not email:
        return JSONResponse({"error": "sign in first"}, status_code=401)
    if not allowed(email):
        return JSONResponse({"error": "too many checks; wait a minute"}, status_code=429)
    try:
        body = await request.json()
        files = body.get("files")
        if not isinstance(files, list):
            raise ValueError
    except Exception:  # noqa: BLE001  (any bad body is the caller's error)
        return JSONResponse({"error": "send {files: [{size, fp, full?}]}"}, status_code=400)
    from dropconfig import PRIVATE_OK
    from starlette.concurrency import run_in_threadpool
    try:
        res = await run_in_threadpool(check, files, email, email in PRIVATE_OK)
    except sqlite3.Error:
        return JSONResponse({"error": "duplicate check unavailable"}, status_code=503)   # the phone just uploads
    return {"files": res}


@router.post("/dupe/skipped")
async def dupe_skipped(request: Request, x_auth_email: str | None = Header(default=None)):
    """Counter only: how many files and bytes the phone did not have to send."""
    if not (x_auth_email or "").strip():
        return JSONResponse({"error": "sign in first"}, status_code=401)
    try:
        b = await request.json()
        count_saved(int(b.get("n", 0)), int(b.get("bytes", 0)))
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "send {n, bytes}"}, status_code=400)
    return {"ok": True}
