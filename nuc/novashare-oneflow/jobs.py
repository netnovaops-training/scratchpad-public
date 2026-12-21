"""jobs.py - one "drop job" per file sent to Novashare, so the one-flow page can show progress (T1075 step 2).

Why (Jason 2026-11-28): after sending a file he wants to see only an animation, how long until it is filed and
tagged, where it went, and a button that opens it in its app. route_file() returns at once, but Paperless and
Jellyfin finish later, so the page needs something to poll. Design: ~/nuc-homelab/todo-code/T1075.md.

A job is one small JSON file in JOBS_DIR (env INTAKE_JOBS, default /srv/unsorted/.jobs, the intake volume, so it
survives a rebuild). No file contents and no email addresses go in it: the owner is the person id, or for a
sign-in that maps to no person, the first 16 hex of sha256(email) (so two unmapped people never share an owner
key "None" and read each other's jobs).

Stages advance from FACTS, never from timers that pretend: a document's "Filed in Paperless" is done when the
file has left /srv/consume (Paperless took it); a shelf stage is done when the file is on the shelf. The one
timed stage is Jellyfin's scan (no Jellyfin token in v1), labelled as "after the next library scan".

Invariant: a stage never goes back (done stays done). All read-advance-write runs under one flock on
JOBS_DIR/.lock and writes go temp-then-rename, so two polls at once never regress a job or leave half a file.

Functions: new_id, create, read, advance, public, eta_seconds, old_jobs, owner_key, open_url_for, plan_for.
Variables: JOBS_DIR, KEEP_DAYS (7), SLOW_SECS (600), GUESS (seconds per kind before 5 finished jobs exist),
JELLYFIN_SCAN_SECS (env, default 900).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import pathlib
import re
import secrets
import statistics
import tempfile
import threading
import time
import urllib.parse

JOBS_DIR = pathlib.Path(os.environ.get("INTAKE_JOBS", "/srv/unsorted/.jobs"))
KEEP_DAYS = 7
SLOW_SECS = 600                          # a stage "now" longer than this = "taking longer than usual"
JELLYFIN_SCAN_SECS = int(os.environ.get("JELLYFIN_SCAN_SECS", "900"))
GUESS = {"book": 60, "comic": 60, "document": 120, "video": 30}   # design T1075 section 2; others: 60
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")   # token_urlsafe(16) is always 22 chars; anything else = no file read
_TLOCK = threading.Lock()


def new_id() -> str:
    """A random 128-bit url-safe id. The id is not the permission: read() still checks the owner."""
    return secrets.token_urlsafe(16)


def owner_key(person: str | None, email: str | None) -> str:
    """Person id when the sign-in maps to one; else 'u-' + 16 hex of sha256(email). Never the email itself."""
    if person:
        return person
    return "u-" + hashlib.sha256((email or "").strip().lower().encode()).hexdigest()[:16]


def _path(job_id: str) -> pathlib.Path | None:
    if not isinstance(job_id, str) or not _ID_RE.match(job_id):
        return None                      # also blocks ../ and absolute paths before any filesystem call
    return JOBS_DIR / f"{job_id}.json"


class _Locked:
    """Thread lock + flock on JOBS_DIR/.lock (uvicorn threads and rescan/sweep processes share the folder)."""

    def __enter__(self):
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        _TLOCK.acquire()
        self.f = open(JOBS_DIR / ".lock", "a")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        try:
            fcntl.flock(self.f, fcntl.LOCK_UN)
            self.f.close()
        finally:
            _TLOCK.release()


def _write(p: pathlib.Path, job: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".job-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(job, f)
    os.replace(tmp, p)


def _load(p: pathlib.Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _outcome(kind: str, res: dict) -> str:
    """duplicate | queued | kept | placed, from route_file()'s result. Statuses seen in the code 2026-11-28:
    app.place: filed, duplicate; torrent.py: queued, held, error. Anything unknown counts as kept (no open
    link, the why text instead), so a new status can never show a false "Filed"."""
    status = res.get("status")
    if status == "duplicate":
        return "duplicate"
    if status == "queued":
        return "queued"
    if res.get("held") or kind in ("held", "unsorted") or status != "filed":
        return "kept"
    return "placed"


def plan_for(kind: str, res: dict) -> list[dict]:
    """The stage list for one placed file. `res` is route_file()'s result (status, path, held, ...).

    Each stage: {name, state: wait|now|done|failed, at, probe}. probe = None (done at create), {"gone": path},
    {"exists": path} or {"after": seconds}. Ending cases (duplicate, held, unsorted, failed) get no open stage.
    """
    now = time.time()
    done = lambda n: {"name": n, "state": "done", "at": now, "probe": None}   # noqa: E731
    stages = [done("Sent"), done("Checked")]
    path = res.get("path") or ""
    end = _outcome(kind, res)
    if end == "duplicate":
        return stages + [done("Already in your library")]
    if end == "queued":                  # torrent.py: qBittorrent took it; its own app shows the download
        return stages + [done("Handed to the downloader")]
    if end == "kept":
        return stages + [done("Kept safe for review")]
    if kind == "document":
        return stages + [{"name": "Filed in Paperless", "state": "now", "at": now, "probe": {"gone": path}}]
    if kind in ("book", "comic"):
        return stages + [{"name": "On your shelf", "state": "now", "at": now, "probe": {"exists": path}}]
    if kind == "video":
        return stages + [
            {"name": "In your video library", "state": "now", "at": now, "probe": {"exists": path}},
            {"name": "Showing in Jellyfin", "state": "wait", "at": None, "probe": {"after": JELLYFIN_SCAN_SECS}},
        ]
    return stages + [{"name": "Filed", "state": "now", "at": now, "probe": {"exists": path}}]


def open_url_for(kind: str, name: str, urls: dict) -> str | None:
    """The 'Open in <app>' link, from drop.toml's [open] table (urls). None when unset or for held/unsorted.

    document: Paperless has no doc id without an API token (none in v1), so it opens a title search for the
    file's stem. UNCHECKED 2026-11-28: the /documents?title_content= form must be tried on the live Paperless.
    """
    base = (urls or {}).get(kind)
    if not base or kind in ("held", "unsorted"):
        return None
    if kind == "document":
        stem = pathlib.PurePosixPath(name).stem
        return f"{base.rstrip('/')}/documents?title_content={urllib.parse.quote(stem)}"
    return base


def create(owner: str, kind: str, name: str, size: int, res: dict, open_url: str | None = None,
           why: str | None = None) -> str:
    """Write a new job for a file route_file() just placed; return its id. Called once per drop."""
    job_id = new_id()
    stages = plan_for(kind, res)
    ending = not any(s["state"] != "done" for s in stages)
    end = _outcome(kind, res)
    duplicate = end == "duplicate"
    kept = end in ("kept", "queued")
    job = {
        "id": job_id, "owner": owner, "kind": kind, "name": name, "size": size,
        "stages": stages, "created": time.time(), "finished": time.time() if ending else None,
        "open_url": None if kept else open_url,
        "why": why if kept else ("Already in your library" if duplicate else None),
        # T1075 step 3: the page needs the ending to pick its heading (Filed / Kept safe / Already there /
        # Handed to the downloader); guessing it from "why" would call a duplicate "kept".
        "end": end,
    }
    with _Locked():
        _write(_path(job_id), job)
    return job_id


def _probe_true(probe: dict | None, prev_done_at: float | None) -> bool:
    if probe is None:
        return True
    if "gone" in probe:
        return not pathlib.Path(probe["gone"]).exists()
    if "exists" in probe:
        return pathlib.Path(probe["exists"]).exists()
    if "after" in probe:
        return prev_done_at is not None and time.time() - prev_done_at >= probe["after"]
    return False


def advance(job: dict) -> bool:
    """Move stages forward from facts (in place). Returns True if anything changed. Never moves one back."""
    changed = False
    prev_at = None
    for s in job["stages"]:
        if s["state"] == "done":
            prev_at = s["at"]
            continue
        if s["state"] == "failed":
            break
        if _probe_true(s.get("probe"), prev_at):
            s["state"], s["at"] = "done", time.time()
            prev_at, changed = s["at"], True
            continue
        if s["state"] == "wait":
            s["state"], s["at"], changed = "now", time.time(), True
        break
    if job.get("finished") is None and all(s["state"] == "done" for s in job["stages"]):
        job["finished"], changed = time.time(), True
    return changed


def read(job_id: str, owner: str) -> dict | None:
    """The job, advanced and saved, when `owner` owns it; None for a bad id, a missing file or someone else's
    job (the caller answers 404 for all three, so a stranger cannot tell which)."""
    p = _path(job_id)
    if p is None:
        return None
    with _Locked():
        job = _load(p)
        if not job or job.get("owner") != owner:
            return None
        if advance(job):
            _write(p, job)
    return job


def eta_seconds(kind: str) -> float:
    """Median seconds created->finished of the last 20 finished jobs of this kind; GUESS until there are 5."""
    took = []
    try:
        files = sorted(JOBS_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        files = []
    for f in files:
        j = _load(f)
        if j and j.get("kind") == kind and j.get("finished"):
            took.append(j["finished"] - j["created"])
            if len(took) == 20:
                break
    if len(took) < 5:
        return float(GUESS.get(kind, 60))
    return float(statistics.median(took))


def public(job: dict) -> dict:
    """What the page may see: no server paths (probes), no owner key."""
    now = time.time()
    left = None
    slow = False
    if not job.get("finished"):
        left = max(0.0, eta_seconds(job["kind"]) - (now - job["created"]))
        slow = any(s["state"] == "now" and s["at"] and now - s["at"] > SLOW_SECS for s in job["stages"])
    return {
        "id": job["id"], "kind": job["kind"], "name": job["name"], "size": job["size"],
        "stages": [{"name": s["name"], "state": s["state"]} for s in job["stages"]],
        "done": bool(job.get("finished")), "seconds_left": None if left is None else round(left),
        "slow": slow, "open_url": job.get("open_url"), "why": job.get("why"), "end": job.get("end"),
    }


def old_jobs(days: int = KEEP_DAYS) -> list[pathlib.Path]:
    """Job files older than `days` (by mtime), for sweep.py to move to trash. Lists only, deletes nothing."""
    cutoff = time.time() - days * 86400
    try:
        return [f for f in JOBS_DIR.glob("*.json") if f.stat().st_mtime < cutoff]
    except OSError:
        return []


def retire_old(days: int = KEEP_DAYS) -> int:
    """Move job files older than `days` into JOBS_DIR/.old/ (never deletes). Returns how many moved.

    Called by sweep.py's house step every 10 minutes (T1075 step 5b, 2026-11-28). A symlink or a file that
    vanished between list and move is skipped; a second run right after moves 0 (test_jobs.py 6b).
    """
    moved = 0
    old_dir = JOBS_DIR / ".old"
    for f in old_jobs(days):
        try:
            if f.is_symlink():
                continue
            old_dir.mkdir(mode=0o700, exist_ok=True)
            os.replace(f, old_dir / f.name)
            moved += 1
        except OSError:
            continue                     # gone already, or busy: the next sweep tries again
    return moved


def stuck_count() -> int:
    """Jobs with a stage 'now' longer than SLOW_SECS (for /healthz). Reads only."""
    n = 0
    now = time.time()
    for f in JOBS_DIR.glob("*.json") if JOBS_DIR.exists() else []:
        j = _load(f)
        if j and not j.get("finished") and any(
                s["state"] == "now" and s["at"] and now - s["at"] > SLOW_SECS for s in j["stages"]):
            n += 1
    return n
