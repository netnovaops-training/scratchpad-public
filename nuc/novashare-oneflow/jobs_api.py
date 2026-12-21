"""jobs_api.py - GET /status/<id> for the one-flow drop page, and start() that route_file() calls (T1075 step 2).

Design: ~/nuc-homelab/todo-code/T1075.md. jobs.py holds the data; this file is the HTTP side and the bridge
from route_file()'s result to a job.

Open-in-app links come from an optional [open] table in drop.toml (book, comic, video, document, photo,
recipe, workout = https URLs). It is read HERE, not in dropconfig.build(), on purpose: build() raises on any bad
value and then the WHOLE config fails closed (nobody recognised). A typo in a link must only cost the button,
never sign-in, so a bad or missing [open] table = no buttons and one log line.

start() never raises: a job that cannot be written must not fail an upload that already succeeded (the old
page ignores the extra "job" field; the new one shows the plain result when it is null).
Functions: open_urls, start, status (route). Variables: router, OPEN.
"""
from __future__ import annotations

import logging
import re
import tomllib

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import JSONResponse

import dropconfig
import jobs
import portal  # WHO: the same table app._person() reads (tests patch portal.WHO)

log = logging.getLogger("jobs_api")
router = APIRouter()
_URL_RE = re.compile(r"^https://[A-Za-z0-9.-]+(:\d+)?(/[^\s\"'<>]*)?$")
_KINDS = ("book", "comic", "video", "document", "photo", "recipe", "workout")


def open_urls(path=dropconfig.CONFIG_PATH) -> dict:
    """kind -> https URL from drop.toml [open]; {} on any problem (bad entries are skipped, not fatal)."""
    try:
        with open(path, "rb") as fh:
            table = tomllib.load(fh).get("open", {})
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    if not isinstance(table, dict):
        log.error("drop.toml [open] is not a table: no open-in-app buttons")
        return {}
    out = {}
    for k, v in table.items():
        if k in _KINDS and isinstance(v, str) and _URL_RE.match(v):
            out[k] = v
        else:
            log.error("drop.toml [open].%s skipped (unknown kind or not an https URL)", k)
    return out


OPEN = open_urls()


def start(email: str, who: str | None, out: dict, name: str) -> str | None:
    """Make the job for one routed file. `out` = route_file()'s merged result (status, path, kind, dest, held,
    why, size). Unsorted (no dest) counts as kept, so it never shows a false 'Filed'. Returns the id or None."""
    try:
        kind = out.get("kind") or "unsorted"
        if not out.get("dest") and kind != "torrent":
            kind = "unsorted"            # classify gave no library: the file sits in unsorted with a note
        # Plain words only (T1075 step 3 browser run, 2026-11-28): this used out["why"], and the sandbox phone
        # screen then showed "sender is jason; model UNREACHABLE (ConnectTimeout) -- unsorted rather than
        # guessed; UNSORTED: ...", which is route_file's note for Jason's log. Same rule as Atomic.plain: the
        # server's why stays in the log and the sidecar; the person gets one of three fixed sentences.
        why = None
        if out.get("held"):
            why = "You can read that library but not add to it, so Jason will file it."
        elif kind == "unsorted":
            why = "Novashare could not tell what this is, so it is kept safe and Jason gets a note."
        elif out.get("status") not in ("filed", "duplicate"):
            why = "It is kept safe and Jason gets a note."
        return jobs.create(jobs.owner_key(who, email), kind, name, int(out.get("size") or 0), out,
                           open_url=jobs.open_url_for(kind, name, OPEN), why=why)
    except Exception as e:  # noqa: BLE001 -- see module docstring: never fail a finished upload
        log.error("job not written for a drop: %s", type(e).__name__)
        return None


@router.get("/status/{job_id}")
def status(job_id: str, x_auth_email: str | None = Header(default=None)):
    """The caller's own job, advanced from facts. 404 for a bad id, a swept job and someone else's job alike."""
    email = (x_auth_email or "").strip().lower()
    if not email:
        raise HTTPException(401, "no identity from the gate")
    who = portal.WHO.get(email)
    job = jobs.read(job_id, jobs.owner_key(who, email))
    if job is None:
        raise HTTPException(404, "This send is too old to show; check the app directly.")
    return JSONResponse(jobs.public(job), headers={"Cache-Control": "no-store"})
