#!/usr/bin/env python3
"""novashare_to_nas.py (2026-12-20, Jason: "I'll ultimately want my photos saved to the nas and videos too", "no duplicates").

Nightly on the NUC (cron 00:47). Photos and camera videos that came through Novashare wait in the photo inbox
(/mnt/vault/photos/inbox/<sender>/..., the Jason-only /photos page) for 2 days so he can still sort or delete them there.
After that this script moves them to the NAS photo library: /volume1/homes/jay/Photos/Novashare/<sender>/<same path>.
The PC's nightly pass then tags them (STAG), turns pictures into WebP and videos into H.264 like the rest of the library.

No duplicates: the NAS library (Photos + _originals-holding/Photos, Synology @eaDir thumbnails and #recycle skipped)
is listed by size; a file whose size matches is hashed on both sides and, if equal, is NOT copied (already there).
Safety: a NUC copy leaves the inbox only after the NAS copy's sha256 equals it; it goes to the inbox trash in the
/photos page's own format (.trash/<epoch>-<hex>/<sender>/<path>, its .intake.json note beside it), which that page
purges after 30 days. A name already used on the NAS by a DIFFERENT file is left in the inbox and logged.

    novashare_to_nas.py [--dry-run] [--age-hours 48] [--only <sender folder>]
Log: one JSON line per run to ~/logs/novashare-to-nas.log (counts and relative names only)."""
import hashlib
import json
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile
import time

INBOX = pathlib.Path("/mnt/vault/photos/inbox")
TRASH = INBOX / ".trash"
NOTE = ".intake.json"
NAS_HOME = "/volume1/homes/jay"
DEST = f"{NAS_HOME}/Photos/Novashare"
INDEX_ROOTS = [f"{NAS_HOME}/Photos", f"{NAS_HOME}/_originals-holding/Photos"]
KEY = str(pathlib.Path.home() / ".ssh" / "id_ed25519_nas")
SSH = ["ssh", "-p", "850", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "LogLevel=ERROR", "-o", "BatchMode=yes"]
HOST = "jay@192.168.1.68"
SKIP_SUFFIX = (NOTE, ".zip", ".part", ".tmp")
LOG = pathlib.Path.home() / "logs" / "novashare-to-nas.log"
DRY = "--dry-run" in sys.argv
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
AGE_H = float(sys.argv[sys.argv.index("--age-hours") + 1]) if "--age-hours" in sys.argv else 48.0


def nas(cmd: str, stdin: str | None = None) -> str:
    r = subprocess.run(SSH + [HOST, cmd], input=stdin, capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        raise RuntimeError(f"nas command failed ({r.returncode}): {r.stderr.strip()[:200]}")
    return r.stdout


def sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def candidates(now: float) -> list[pathlib.Path]:
    """Files under a sender folder, no dot folder or note/zip/partial, older than AGE_H by both mtime and ctime."""
    out = []
    for sender in sorted(d for d in INBOX.iterdir() if d.is_dir() and not d.name.startswith(".")):
        if ONLY and sender.name != ONLY:
            continue
        for f in sender.rglob("*"):
            rel = f.relative_to(INBOX)
            if not f.is_file() or f.is_symlink() or any(p.startswith(".") for p in rel.parts):
                continue
            if f.name.endswith(SKIP_SUFFIX):
                continue
            st = f.stat()
            if now - max(st.st_mtime, st.st_ctime) < AGE_H * 3600:
                continue
            out.append(f)
    return out


def nas_index() -> tuple[dict[int, list[str]], set[str]]:
    roots = " ".join(shlex.quote(r) for r in INDEX_ROOTS)
    raw = nas(f"find {roots} \\( -name '@eaDir' -o -name '#recycle' \\) -prune -o -type f -printf '%s\\t%p\\n' 2>/dev/null; true")
    by_size: dict[int, list[str]] = {}
    paths = set()
    for line in raw.splitlines():
        s, _, p = line.partition("\t")
        if s.isdigit() and p:
            by_size.setdefault(int(s), []).append(p)
            paths.add(p)
    return by_size, paths


def nas_sums(paths: list[str]) -> dict[str, str]:
    if not paths:
        return {}
    out = nas("xargs -0 sha256sum 2>/dev/null; true", stdin="\0".join(paths))
    sums = {}
    for line in out.splitlines():
        h, _, p = line.partition("  ")
        sums[p] = h
    return sums


def to_trash(files: list[pathlib.Path]) -> None:
    batch = TRASH / f"{time.time():.3f}-{os.urandom(3).hex()}"
    for f in files:
        dest = batch / f.relative_to(INBOX)
        dest.parent.mkdir(parents=True, exist_ok=True)
        for note in (f.with_name(f.name + NOTE), f.with_name(f.stem + NOTE)):
            if note.is_file():
                note.rename(dest.parent / note.name)
                break
        f.rename(dest)


def main() -> None:
    now = time.time()
    files = candidates(now)
    res = {"at": time.strftime("%F %T"), "dry_run": DRY, "waiting": 0, "looked_at": len(files),
           "copied": 0, "duplicates": 0, "name_taken": [], "failed": []}
    if not files:
        return write(res)
    by_size, nas_paths = nas_index()
    local = {f: sha(f) for f in files}
    sizes = {f: f.stat().st_size for f in files}
    match = sorted({p for f in files for p in by_size.get(sizes[f], [])})
    known = set(nas_sums(match).values())
    dups = [f for f in files if local[f] in known]
    todo = []
    for f in files:
        if f in dups:
            continue
        target = f"{DEST}/{f.relative_to(INBOX).as_posix()}"
        if target in nas_paths:   # same name, different bytes (an equal file would be a duplicate)
            res["name_taken"].append(f.relative_to(INBOX).as_posix())
            continue
        todo.append(f)
    res["duplicates"] = len(dups)
    if DRY:
        res["copied"] = len(todo)
        return write(res)
    if todo:
        with tempfile.NamedTemporaryFile("w", delete=False) as lst:
            lst.write("\n".join(f.relative_to(INBOX).as_posix() for f in todo) + "\n")
        # Synology refuses rsync for this account ("Permission denied"), so a tar stream over ssh (keeps mtimes)
        tar = subprocess.Popen(["tar", "-C", str(INBOX), "-cf", "-", "-T", lst.name], stdout=subprocess.PIPE)
        r = subprocess.run(SSH + [HOST, f"mkdir -p {shlex.quote(DEST)} && tar -C {shlex.quote(DEST)} -xf -"],
                           stdin=tar.stdout, capture_output=True, text=True, timeout=6 * 3600)
        tar.stdout.close()
        tar.wait()
        os.unlink(lst.name)
        if r.returncode != 0 or tar.returncode != 0:
            res["copy"] = f"tar exit {tar.returncode}/{r.returncode}: {r.stderr.strip()[:200]}"
        got = nas_sums([f"{DEST}/{f.relative_to(INBOX).as_posix()}" for f in todo])
        ok = [f for f in todo if got.get(f"{DEST}/{f.relative_to(INBOX).as_posix()}") == local[f]]
        res["failed"] = [f.relative_to(INBOX).as_posix() for f in todo if f not in ok]
        res["copied"] = len(ok)
        to_trash(ok)
    to_trash(dups)
    write(res)


def write(res: dict) -> None:
    res["waiting"] = sum(1 for d in INBOX.iterdir() if d.is_dir() and not d.name.startswith(".")
                         for f in d.rglob("*") if f.is_file() and not f.name.endswith(NOTE))
    line = json.dumps(res)
    if not DRY:
        LOG.parent.mkdir(exist_ok=True)
        with open(LOG, "a") as f:
            f.write(line + "\n")
    print(line)


if __name__ == "__main__":
    main()
