"""trim.py - Abyss "Save to library" for the in-browser video trimmer, 2026-11-24 (to-do T0999).

Jason (11-24, plan functional-greeting-horizon step 9, trimmer part): "an in-browser trimmer; if something
lightweight already exists, use it; save the output to the library so Synology puts it on my phone, or send it."

THE TRIMMER IS IN THE BROWSER (static/trim.js + the vendored Mediabunny, static/mediabunny.js). It cuts at key frames
without re-encoding, BEFORE anything is encrypted, for every video or sound source (/new uploads, library and Find
picks, the Novashare handover; /album adds, Find, the Share sheet tray). The trimmed File then goes through the very
same encrypt-then-upload code as an untrimmed one. This module is ONLY the optional "Save to library" upload: the
trimmed clip, in the clear, from Jason's browser to a configured folder, so Synology Photos shows it on his phone.

SIX ANSWERS (backend-design:design, 2026-11-24)
  1 Context: one HTTP route in the Abyss FastAPI app. Caller: Jason's browser on /new or /album/ (admin: Caddy SSO +
    the admin matcher + X-Abyss-Proxy; app.gate checks /api/trim* once, the handler again). No queue, no third
    party; the browser retries only when Jason taps again.
  2 Data: one new file per save, OUT/YYYY/MM/<name>-trim.<ext> (OUT = ABYSS_TRIM_OUT, default <ABYSS_DATA>/trimmed-out;
    live 2026-11-24: the NUC staging folder ~/abyss-data/trimmed-out; later the NAS folder
    /volume1/homes/jay/Photos/Library/Trimmed once Jason picks a write-capable credential, see README-TRIM.md).
    Invariants: never overwrite (an existing name gets -2, -3, ...); never write outside OUT (the name is reduced
    to safe characters, no separator, and the final real path is checked under OUT's real path); never a partial
    file under the final name (written to .part-<random> in the same folder, then moved onto a name reserved with
    O_EXCL); only real media (the extension is from a fixed list and the first bytes must match it); at most
    ABYSS_TRIM_MAX_MB (default 200, the Abyss upload limit); 512 MB must stay free.
  3 Failures: 400 bad name / extension / not that kind of file (plain words), 403 not admin, 411 no length, 413 too
    big, 429 two saves already running, 503 not set up (folder missing or not writable) or the disk is nearly full.
    {"error"}. A failed save leaves nothing behind (the .part file is removed).
  4 Authorization: admin only (app.gate + core.admin here, which needs the proxy secret). The path is built by the
    server from a sanitised name and today's date; the client never names a folder.
  5 Idempotence/concurrency: each save makes a new file (a second tap makes "-trim-2"; Jason sees the name).
    Names are reserved with O_CREAT|O_EXCL, so two saves of the same name never collide. At most 2 at a time.
  6 Observability: one print line per save or refusal (month folder, size, extension; never the file name, which
    can be personal). /healthz unchanged.
"""
from __future__ import annotations

import asyncio
import os
import re
import secrets
import shutil
import threading
import time
import unicodedata
from urllib.parse import unquote

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

import app as core

router = APIRouter()
DEFAULT_OUT = os.path.join(core.DATA, "trimmed-out")
OUT = os.environ.get("ABYSS_TRIM_OUT", "") or DEFAULT_OUT
LABEL = os.environ.get("ABYSS_TRIM_LABEL", "Trimmed")      # shown to Jason in front of YYYY/MM/name
MAX_BYTES = int(os.environ.get("ABYSS_TRIM_MAX_MB", "200")) * 1048576
KEEP_FREE = 512 * 1048576
MAX_RUNNING = 2
NAME_MAX = 80
# The containers Mediabunny writes in the copy path (trim.js OUT_FORMATS) -> a check of the first bytes.
EXTS = ("mp4", "m4a", "mov", "webm", "mkv", "mp3", "wav", "ogg", "flac", "aac")
_running = 0
_rlock = threading.Lock()


def _err(code: int, msg: str) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


def _say(msg: str) -> None:
    print("abyss trim " + msg, flush=True)


def safe_name(raw: str) -> str:
    """A file-name stem that is safe on ext4, Btrfs (Synology) and Windows: the last path part only, its extension
    and a trailing "-trim" dropped, accents folded to ASCII, anything but letters, digits, space . _ ( ) - made "_",
    no leading dot, at most 80 characters. "" when nothing is left."""
    s = unquote(raw or "")[:400]
    s = re.split(r"[\\/]", s)[-1]
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", s)
    s = re.sub(r"[^A-Za-z0-9 ._()-]+", "_", s)
    s = re.sub(r"[ _]{2,}", "_", s)
    s = re.sub(r"(-trim(-\d+)?)+$", "", s, flags=re.I)
    s = s.strip(" ._-")[:NAME_MAX].strip(" ._-")
    return s


def kind_ok(ext: str, head: bytes) -> bool:
    """The first bytes match the extension (so the folder only ever gets the media it claims to be)."""
    if ext in ("mp4", "m4a", "mov"):
        return len(head) >= 8 and (head[4:8] == b"ftyp" or (ext == "mov" and head[4:8] in (b"moov", b"wide", b"mdat", b"free")))
    if ext in ("webm", "mkv"):
        return head[:4] == b"\x1aE\xdf\xa3"
    if ext == "mp3":
        return head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
    if ext == "wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext == "ogg":
        return head[:4] == b"OggS"
    if ext == "flac":
        return head[:4] == b"fLaC"
    if ext == "aac":
        return len(head) >= 2 and head[0] == 0xFF and head[1] & 0xF6 == 0xF0
    return False


def _under(path: str, root: str) -> bool:
    rp, rr = os.path.realpath(path), os.path.realpath(root)
    return rp.startswith(rr.rstrip(os.sep) + os.sep)


def _month_dir(now: float) -> str:
    t = time.localtime(now)
    d = os.path.join(OUT, "%04d" % t.tm_year, "%02d" % t.tm_mon)
    os.makedirs(d, mode=0o750, exist_ok=True)
    if not _under(d, OUT):                              # a symlinked year/month folder pointing elsewhere
        raise PermissionError("month folder outside the output folder")
    return d


def _reserve(d: str, stem: str, ext: str) -> str:
    """Create an empty file under the first free name <stem>-trim[-N].<ext> (O_EXCL: never overwrite, no race)."""
    for n in range(1, 1000):
        name = "%s-trim%s.%s" % (stem, "" if n == 1 else "-%d" % n, ext)
        full = os.path.join(d, name)
        try:
            fd = os.open(full, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o640)
        except FileExistsError:
            continue
        os.close(fd)
        return full
    raise FileExistsError("no free name")


@router.post("/api/trim/save")
async def save(request: Request):
    """Body = the trimmed clip (application/octet-stream). Headers: X-Abyss-Name (the original file name,
    percent-encoded), X-Abyss-Ext (one of EXTS). -> 201 {"saved": "Trimmed/YYYY/MM/<name>-trim.<ext>", "size"}."""
    global _running
    if not core.admin(request):
        return _err(403, "Only Jason can save to the library.")
    ext = (request.headers.get("x-abyss-ext") or "").strip().lower()
    if ext not in EXTS:
        return _err(400, "That kind of file can't be saved here (MP4, MOV, WebM, MKV and sound files only).")
    stem = safe_name(request.headers.get("x-abyss-name") or "") or "clip"
    try:
        size = int(request.headers.get("content-length") or "-1")
    except ValueError:
        size = -1
    if size < 0:
        return _err(411, "The clip's size is missing.")
    if size > MAX_BYTES:
        return _err(413, "The clip is over %d MB." % (MAX_BYTES // 1048576))
    if size < 16:
        return _err(400, "The clip is empty.")
    if OUT == DEFAULT_OUT and not os.path.isdir(OUT):   # the default staging folder (in /data) is made on first use;
        try:                                            # a configured one (a NAS mount later) must already exist
            os.makedirs(OUT, mode=0o750, exist_ok=True)
        except OSError:
            pass
    if not os.path.isdir(OUT) or not os.access(OUT, os.W_OK):
        _say("refused: output folder missing or not writable")
        return _err(503, "Save to library isn't set up on the server yet.")
    if shutil.disk_usage(OUT).free < size + KEEP_FREE:
        _say("refused: disk nearly full")
        return _err(503, "The library disk is nearly full.")
    with _rlock:
        if _running >= MAX_RUNNING:
            return _err(429, "Two saves are already running. Try again in a moment.")
        _running += 1
    tmp = final = ""
    try:
        try:
            d = await asyncio.to_thread(_month_dir, time.time())
        except OSError:
            _say("refused: month folder")
            return _err(503, "Save to library isn't set up on the server yet.")
        tmp = os.path.join(d, ".part-" + secrets.token_hex(8))
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o640)
        got, head = 0, b""
        with os.fdopen(fd, "wb") as f:
            async for chunk in request.stream():       # bounded: a lying Content-Length cannot write more
                got += len(chunk)
                if got > size or got > MAX_BYTES:
                    return _err(413, "The clip is bigger than it said.")
                if len(head) < 16:
                    head += chunk[:16 - len(head)]
                await asyncio.to_thread(f.write, chunk)
            await asyncio.to_thread(f.flush)
            await asyncio.to_thread(os.fsync, f.fileno())
        if got != size:
            return _err(400, "The clip didn't arrive whole. Try again.")
        if not kind_ok(ext, head):
            _say("refused: not a .%s file" % ext)
            return _err(400, "That isn't a .%s file." % ext)
        final = await asyncio.to_thread(_reserve, d, stem, ext)
        if not _under(final, OUT):
            raise PermissionError("outside")
        os.replace(tmp, final)                        # onto our own empty reservation: never someone else's file
        tmp = ""
        rel = os.path.relpath(final, OUT).replace(os.sep, "/")
        _say("saved %s %d bytes .%s" % (os.path.dirname(rel), got, ext))
        return JSONResponse({"saved": LABEL + "/" + rel, "size": got}, status_code=201)
    except (OSError, ClientDisconnect) as e:
        _say("failed: " + type(e).__name__)
        if final and os.path.exists(final) and os.path.getsize(final) == 0:
            os.unlink(final)
        return _err(503, "The clip couldn't be saved. Nothing was kept.")
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
        with _rlock:
            _running -= 1
