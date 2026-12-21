#!/usr/bin/env python3
"""download_scan.py - virus-check everything that lands in the NAS Downloads share; quarantine what is flagged
(2026-11-23, Jason: "Yes, scan + quarantine").

    python3 download_scan.py            loop forever (the download-scan container)
    python3 download_scan.py --once     one pass, then exit (tests)

Who writes into Downloads: the sandbox Firefox and qBittorrent on the Pi, and Tor Browser on the NUC.
Every INTERVAL seconds it walks DL_ROOT and, for each finished file it has not seen in this exact version
(path + size + mtime), streams it to ClamAV (clamd INSTREAM, the same clamd the drop app uses):
  clean    -> remembered, left in place
  infected -> moved to DL_ROOT/.quarantine/<time>-<name> with <same>.why.json (signature, original path, time),
              and one line appended to ALERT (nuc_alert_mail.py emails it to Jason)
  too big  -> over CLAMD_MAX_MB (clamd's stream limit, 100 MB in the image); remembered as "unscanned" and listed
              in DL_ROOT/.scan-report.txt (big videos and ISOs are normal here; they are not moved)
  error    -> clamd down or the file vanished: NOT remembered, tried again next pass
"Finished" = not a partial name (.!qB .part .crdownload .tmp .download) and unchanged for SETTLE seconds.
Single process, single thread: the state DB and the moves have no concurrent writer (race review lesson).
State: STATE (SQLite) with one row per file version. Never deletes a download.
Env: DL_ROOT (/downloads), CLAMD_HOST (clamav), CLAMD_PORT (3310), CLAMD_MAX_MB (95), STATE (/state/scan.db),
ALERT (/alerts/download-scan.alert), INTERVAL (60), SETTLE (120).
Variables: db (state), key (relpath|size|mtime_ns), res (clean/infected/unscanned/error, detail).

SEND TO NOVASHARE (2026-11-23, Jason: "let me share the Tor to novashare"): a file saved under DL_ROOT/To Novashare/
that scans clean (or is a video too big to scan; intake checks again) is streamed to intake's /upload as SEND_AS,
the same service door the PC's /app/file uses (X-Drop-Key = INTAKE_KEY; this container must be in
INTAKE_SERVICE_PEERS). Success -> the file moves to To Novashare/sent/ with <name>.result.json (intake's answer).
Failure -> <name>.error.json next to it, retried next pass; after SEND_TRIES failures it moves to To Novashare/failed/.
Env: INTAKE_URL (http://intake:8100/upload), INTAKE_KEY (from the Pass refs, never in a file), SEND_AS (an address
that maps to a person in drop.toml), SEND_TRIES (3).
"""
from __future__ import annotations

import http.client
import json
import os
import pathlib
import socket
import sqlite3
import struct
import sys
import time
import urllib.parse
import uuid

ROOT = pathlib.Path(os.environ.get("DL_ROOT", "/downloads"))
HOST = os.environ.get("CLAMD_HOST", "clamav")
PORT = int(os.environ.get("CLAMD_PORT", "3310"))
MAX = int(os.environ.get("CLAMD_MAX_MB", "95")) * 1048576
STATE = pathlib.Path(os.environ.get("STATE", "/state/scan.db"))
ALERT = pathlib.Path(os.environ.get("ALERT", "/alerts/download-scan.alert"))
INTERVAL = int(os.environ.get("INTERVAL", "60"))
SETTLE = int(os.environ.get("SETTLE", "120"))
PARTIAL = (".!qb", ".part", ".crdownload", ".tmp", ".download")
QUAR = ".quarantine"
SEND_DIR = "To Novashare"
INTAKE_URL = os.environ.get("INTAKE_URL", "http://intake:8100/upload")
INTAKE_KEY = os.environ.get("INTAKE_KEY", "")
SEND_AS = os.environ.get("SEND_AS", "")
SEND_TRIES = int(os.environ.get("SEND_TRIES", "3"))
VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".wmv", ".mpg", ".mpeg", ".ts", ".3gp"}


class _Body:
    """A multipart body read in 1 MB pieces: preamble + the file + epilogue, with a known total length, so a
    10 GB video is never held in memory and intake's Content-Length check sees the real size."""

    def __init__(self, path: pathlib.Path, boundary: str):
        name = path.name.replace('"', "_").replace("\r", "").replace("\n", "")
        self.parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode(),
            path, f"\r\n--{boundary}--\r\n".encode()]
        self.length = len(self.parts[0]) + path.stat().st_size + len(self.parts[2])

    def __iter__(self):
        yield self.parts[0]
        with self.parts[1].open("rb") as f:
            while chunk := f.read(1 << 20):
                yield chunk
        yield self.parts[2]


def send_to_novashare(p: pathlib.Path) -> tuple[bool, dict]:
    """POST one file to intake /upload. (ok, answer) - never raises."""
    if not (INTAKE_KEY and SEND_AS):
        return False, {"error": "INTAKE_KEY or SEND_AS not set"}
    u = urllib.parse.urlsplit(INTAKE_URL)
    boundary = uuid.uuid4().hex
    body = _Body(p, boundary)
    try:
        c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
        c.request("POST", u.path or "/upload", body=iter(body), headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(body.length),
            "X-Drop-Key": INTAKE_KEY, "X-Auth-Email": SEND_AS})
        r = c.getresponse()
        raw = r.read(65536).decode("utf-8", "replace")
        c.close()
    except OSError as e:
        return False, {"error": type(e).__name__}
    try:
        ans = json.loads(raw)
    except ValueError:
        ans = {"body": raw[:500]}
    ans["http_status"] = r.status
    return r.status == 200, ans


def handle_send(p: pathlib.Path, rel: pathlib.PurePath) -> str:
    """For a clean file under To Novashare/: send it, then move it to sent/ or (after SEND_TRIES) failed/."""
    base = ROOT / SEND_DIR
    ok, ans = send_to_novashare(p)
    if ok:
        dest_dir = base / "sent"
    else:
        err = p.with_name(p.name + ".error.json")
        tries = 1
        try:
            tries = json.loads(err.read_text()).get("tries", 0) + 1
        except (OSError, ValueError):
            pass
        err.write_text(json.dumps({**ans, "tries": tries, "at": time.strftime("%F %T")}, indent=1))
        if tries < SEND_TRIES:
            log(f"send try {tries}/{SEND_TRIES} failed for {rel}: {ans.get('error') or ans.get('http_status')}")
            return "send-retry"
        dest_dir = base / "failed"
        ans["tries"] = tries
    dest_dir.mkdir(exist_ok=True)
    dest = dest_dir / p.name
    n = 2
    while dest.exists():
        dest = dest_dir / f"{p.stem}-{n}{p.suffix}"
        n += 1
    os.replace(p, dest)
    dest.with_name(dest.name + (".result.json" if ok else ".error.json")).write_text(
        json.dumps({**ans, "was": str(rel), "at": time.strftime("%F %T")}, indent=1))
    stale = p.with_name(p.name + ".error.json")
    if stale.exists():
        stale.unlink()                   # its content is in the new note next to the moved file
    log(f"{'SENT' if ok else 'SEND FAILED'} {rel} -> {dest.relative_to(ROOT)} ({ans.get('status') or ans.get('http_status')})")
    return "sent" if ok else "send-failed"


def log(msg: str) -> None:
    print(time.strftime("%F %T"), msg, flush=True)


def clamd(path: pathlib.Path) -> tuple[str, str]:
    """Stream one file to clamd. ('clean'|'infected'|'error', detail)."""
    try:
        with socket.create_connection((HOST, PORT), timeout=120) as s, path.open("rb") as f:
            s.sendall(b"zINSTREAM\0")
            while chunk := f.read(1 << 20):
                s.sendall(struct.pack("!L", len(chunk)) + chunk)
            s.sendall(struct.pack("!L", 0))
            reply = b""
            while not reply.endswith(b"\0"):
                part = s.recv(4096)
                if not part:
                    break
                reply += part
    except OSError as e:
        return "error", type(e).__name__
    text = reply.rstrip(b"\0").decode("utf-8", "replace")
    if text.endswith("OK"):
        return "clean", ""
    if text.endswith("FOUND"):
        return "infected", text.split(":", 1)[-1].replace("FOUND", "").strip()
    return "error", text[-120:]


def open_db() -> sqlite3.Connection:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STATE)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, result TEXT NOT NULL, detail TEXT, at TEXT NOT NULL)")
    return db


def finished(p: pathlib.Path, now: float) -> bool:
    n = p.name.lower()
    return not n.startswith(".") and not n.endswith(PARTIAL) and now - p.stat().st_mtime >= SETTLE


def quarantine(p: pathlib.Path, sig: str) -> pathlib.Path:
    q = ROOT / QUAR
    q.mkdir(exist_ok=True)
    dest = q / f"{time.strftime('%Y%m%d-%H%M%S')}-{p.name}"
    n = 2
    while dest.exists():
        dest = q / f"{time.strftime('%Y%m%d-%H%M%S')}-{n}-{p.name}"
        n += 1
    os.replace(p, dest)                      # same share: a rename, never a copy-then-delete
    dest.with_name(dest.name + ".why.json").write_text(json.dumps(
        {"signature": sig, "was": str(p.relative_to(ROOT)), "at": time.strftime("%F %T")}, indent=1))
    ALERT.parent.mkdir(parents=True, exist_ok=True)
    with ALERT.open("a", encoding="utf-8") as a:
        a.write(f"{time.strftime('%F %T')} download-scan: QUARANTINED {p.relative_to(ROOT)} ({sig}) -> {QUAR}/{dest.name}\n")
    return dest


def _to_send(rel: pathlib.PurePath) -> bool:
    """A file waiting in To Novashare/ itself (not its sent/ or failed/ folders, not a note)."""
    return (len(rel.parts) >= 2 and rel.parts[0] == SEND_DIR and rel.parts[1] not in ("sent", "failed")
            and not rel.name.endswith((".error.json", ".result.json")))


def _sendable(p: pathlib.Path, res: str) -> bool:
    return res == "clean" or (res == "unscanned" and p.suffix.lower() in VIDEO_EXT)


def one_pass(db: sqlite3.Connection) -> dict:
    counts = {"clean": 0, "infected": 0, "unscanned": 0, "error": 0, "waiting": 0, "sent": 0, "send-failed": 0,
              "send-retry": 0}
    now = time.time()
    for p in sorted(ROOT.rglob("*")):
        try:
            rel = p.relative_to(ROOT)
            if rel.parts[0] == QUAR or any(x.startswith(".") for x in rel.parts) or not p.is_file():
                continue
            if rel.parts[0] == SEND_DIR and not _to_send(rel):
                continue                 # sent/, failed/ and the notes are done with
            st = p.stat()
            key = f"{rel}|{st.st_size}|{st.st_mtime_ns}"
            row = db.execute("SELECT result FROM seen WHERE key=?", (key,)).fetchone()
            if row:
                if _to_send(rel) and _sendable(p, row[0]):   # scanned before, send failed last time: try again
                    counts[handle_send(p, rel)] += 1
                continue
            if not finished(p, now):
                counts["waiting"] += 1
                continue
            if st.st_size > MAX:
                res, detail = "unscanned", f"{st.st_size // 1048576} MB is over the {MAX // 1048576} MB scan limit"
            else:
                res, detail = clamd(p)
        except OSError as e:             # vanished or unreadable mid-pass: try again next time
            res, detail, key = "error", type(e).__name__, None
        counts[res] += 1
        if res == "error":
            log(f"error {p.name}: {detail}")
            continue
        if res == "infected":
            dest = quarantine(p, detail)
            log(f"QUARANTINED {rel} ({detail}) -> {dest.name}")
        db.execute("INSERT OR REPLACE INTO seen VALUES (?,?,?,?)", (key, res, detail, time.strftime("%F %T")))
        db.commit()
        if res != "infected" and _to_send(rel) and _sendable(p, res):
            counts[handle_send(p, rel)] += 1
    rows =db.execute("SELECT key, detail FROM seen WHERE result='unscanned' ORDER BY at DESC LIMIT 200").fetchall()
    try:
        (ROOT / ".scan-report.txt").write_text(
            "Downloads too big for the virus check (not moved):\n" + "".join(f"  {k.split('|')[0]}  ({d})\n" for k, d in rows))
    except OSError:
        pass
    return counts


def main() -> int:
    db = open_db()
    if "--once" in sys.argv:
        print(json.dumps(one_pass(db)))
        return 0
    log(f"watching {ROOT} every {INTERVAL}s (clamd {HOST}:{PORT})")
    while True:
        c = one_pass(db)
        if any(c[k] for k in ("clean", "infected", "unscanned", "error", "sent", "send-failed", "send-retry")):
            log(f"pass: {c}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
