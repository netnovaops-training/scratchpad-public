"""writer.py: the only Phototag process that changes files on the NAS. Drains the pending_writes outbox.

Per file:
  1. the desired tags come from the DB at write time (newest state wins; a replay writes the same tags)
  2. path must still exist with the size/mtime the indexer saw, else re-index first (file moved or changed)
  3. copy to local /tmp, write with exiftool, check pixels (or video streams) unchanged, read back = desired
  4. first write of a file: the untouched original is copied to <Photos>/.phototag-backup/<path> (kept 14 days)
  5. upload as <name>.phototag-part next to it, then rename over the original (same share = atomic)
Failures: retried with backoff; after 5 attempts the row is 'parked' and listed on the status page.
Also publishes DATA/pending_paths.txt every cycle: webp_convert.py skips those paths and refuses to run if the
list is missing or older than 5 minutes, so a photo is never converted while its tags are still being written.
"""
import os
import shutil
import tempfile
import time

import meta
from common import (BACKUP_DAYS, BACKUP_DIR, DATA, PENDING_LIST, PHOTOS, abs_of, connect, log, tx)

CYCLE_S, BATCH, MAX_ATTEMPTS = 3, 20, 5


def _clamp(x, y, w, h):
    """Face boxes can stick out past the picture edge; exiftool trims them on write (13 read-back failures,
    12-22), so write the trimmed box and compare against that."""
    x0, y0, x1, y1 = max(0.0, x), max(0.0, y), min(1.0, x + w), min(1.0, y + h)
    return {"x": x0, "y": y0, "w": max(0.0, x1 - x0), "h": max(0.0, y1 - y0)}


def desired(con, photo):
    """(subjects, regions) the file should carry, given what is in it now."""
    path = abs_of(photo["path"])
    now = meta.read_many([path]).get(path, {"subject": [], "regions": []})
    # keywords Phototag may remove = names in its own regions in this file (a name it wrote earlier). Any other
    # keyword, even one that equals a person's name, was put there by someone else and is kept.
    names = {r["name"] for r in now["regions"] if meta.owned(r) and r["name"]}
    mine = con.execute(
        "SELECT i.name, i.kind, a.source, a.score, d.x, d.y, d.w, d.h FROM assignments a "
        "JOIN detections d ON d.id=a.detection_id JOIN identities i ON i.id=a.identity_id "
        "WHERE d.photo_id=? AND a.source IN ('accepted','auto') ORDER BY i.name", (photo["id"],)).fetchall()
    keep = [s for s in now["subject"] if s not in names]
    assigned = []
    for m in mine:
        if m["name"] not in assigned:
            assigned.append(m["name"])
    subjects = keep + [n for n in assigned if n not in keep]
    regions = [r for r in now["regions"] if not meta.owned(r)]
    if photo["kind"] == "photo":
        seen = set()
        for m in mine:
            key = (m["name"], round(m["x"], 3), round(m["y"], 3))
            if key in seen:
                continue
            seen.add(key)
            regions.append({"name": m["name"], "type": "Pet" if m["kind"] == "pet" else "Face",
                            "description": "accepted" if m["source"] == "accepted" else f"auto {m['score']:.2f}",
                            **_clamp(m["x"], m["y"], m["w"], m["h"])})
    return path, now, subjects, regions


def real_ext(path):
    """Extension matching the file's actual bytes (magic number); the file's own extension if unknown."""
    with open(path, "rb") as f:
        head = f.read(12)
    if head[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return os.path.splitext(path)[1]


def write_one(con, photo):
    path, now, subjects, regions = desired(con, photo)
    if not os.path.exists(path):
        raise FileNotFoundError("file is gone (moved or converted); it will be re-indexed")
    st = os.stat(path)
    if st.st_size != photo["size"] or abs(st.st_mtime - photo["mtime"]) >= 1:
        raise RuntimeError("file changed since it was indexed; re-index before writing")
    video = photo["kind"] == "video"
    if meta.matches(now, subjects, regions, video):
        return "already"
    with tempfile.TemporaryDirectory() as td:
        # 12-22: 46 files carry the wrong extension (JPEG named .png and the reverse); exiftool refuses to write
        # them. The work copy gets the real type's extension; the original keeps its name (os.replace below).
        work = os.path.join(td, "work" + real_ext(path))
        shutil.copy2(path, work)
        before = meta.media_hash(work)
        meta.write(work, subjects, regions)
        if meta.media_hash(work) != before:
            raise RuntimeError("picture changed during tag write; original left untouched")
        if not meta.matches(meta.read_many([work])[work], subjects, regions, video):
            raise RuntimeError("tags read back differently; original left untouched")
        bak = os.path.join(PHOTOS, BACKUP_DIR, photo["path"])
        if not os.path.exists(bak):
            os.makedirs(os.path.dirname(bak), exist_ok=True)
            shutil.copyfile(path, bak)       # mtime = now, so the 14-day purge counts from the backup day
        part = path + ".phototag-part"
        shutil.copyfile(work, part)
        if os.path.getsize(part) != os.path.getsize(work):
            os.remove(part)
            raise RuntimeError("upload incomplete")
        os.replace(part, path)
    st = os.stat(path)
    with tx(con):
        con.execute("UPDATE photos SET size=?, mtime=? WHERE id=?", (st.st_size, st.st_mtime, photo["id"]))
    return "written"


def publish_pending(con):
    rows = con.execute("SELECT p.path FROM pending_writes w JOIN photos p ON p.id=w.photo_id").fetchall()
    tmp = PENDING_LIST + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("# Phototag: tags still being written; webp_convert.py must skip these. Rewritten every cycle.\n")
        for r in rows:
            f.write(r[0] + "\n")
    os.replace(tmp, PENDING_LIST)
    # Converter link (design 2026-12-21): people/animal photos become convertible once every detected face/pet
    # has a decision (accepted, auto or rejected) and nothing is waiting to be written. A photo with no detections
    # counts as decided. size+mtime let webp_convert.py refuse a file that changed since Phototag looked at it.
    conv = con.execute(
        "SELECT p.path, p.size, p.mtime FROM photos p WHERE p.status='ok' AND COALESCE(p.nsfw,0)=0 "
        "AND NOT EXISTS (SELECT 1 FROM pending_writes w WHERE w.photo_id=p.id) "
        "AND NOT EXISTS (SELECT 1 FROM detections d LEFT JOIN assignments a ON a.detection_id=d.id "
        "                WHERE d.photo_id=p.id AND a.detection_id IS NULL)").fetchall()
    _write_list(os.path.join(DATA, "convertible_paths.txt"),
                "# Phototag: every face/pet decided; webp_convert.py may convert these if size+mtime still match.", conv)
    # NSFW photos still convert (design), but holding_purge.py must keep their originals.
    quar = con.execute("SELECT path, size, mtime FROM photos WHERE COALESCE(nsfw,0)=1").fetchall()
    _write_list(os.path.join(DATA, "quarantine_paths.txt"),
                "# Phototag: NSFW-flagged; holding_purge.py must keep these originals.", quar)


def _write_list(path, header, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        for p, size, mtime in rows:
            f.write(f"{p}\t{size}\t{int(mtime or 0)}\n")
    os.replace(tmp, path)


def purge_backups():
    root = os.path.join(PHOTOS, BACKUP_DIR)
    cutoff = time.time() - BACKUP_DAYS * 86400
    n = 0
    for cur, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(cur, f)
            if os.path.getmtime(p) < cutoff:
                os.remove(p)
                n += 1
    if n:
        log("info", "backup.purge", removed=n, days=BACKUP_DAYS)


def cycle(con):
    now = time.time()
    rows = con.execute(
        "SELECT w.photo_id, w.attempts, w.request_id, p.* FROM pending_writes w JOIN photos p ON p.id=w.photo_id "
        "WHERE w.state IN ('queued','failed') AND (w.state='queued' OR w.queued_at + 30 * (1 << w.attempts) < ?) "
        "ORDER BY w.queued_at LIMIT ?", (now, BATCH)).fetchall()
    for r in rows:
        with tx(con):
            con.execute("UPDATE pending_writes SET state='writing' WHERE photo_id=?", (r["photo_id"],))
        t0 = time.time()
        try:
            res = write_one(con, r)
            with tx(con):
                # an edit that arrived while writing re-queued the row (queued_at moved): keep it for the next cycle
                con.execute("DELETE FROM pending_writes WHERE photo_id=? AND queued_at<=?", (r["photo_id"], t0))
                con.execute("UPDATE pending_writes SET state='queued' WHERE photo_id=? AND state='writing'",
                            (r["photo_id"],))
            log("info", "write.file", path=r["path"], result=res, request_id=r["request_id"],
                duration_ms=int((time.time() - t0) * 1000))
        except Exception as e:  # recorded on the row and retried; the original file is never half-written
            att = r["attempts"] + 1
            state = "parked" if att >= MAX_ATTEMPTS else "failed"
            with tx(con):
                con.execute("UPDATE pending_writes SET state=?, attempts=?, last_error=?, queued_at=? "
                            "WHERE photo_id=?", (state, att, f"{type(e).__name__}: {e}"[:300], time.time(),
                                                 r["photo_id"]))
            log("error", "write.file", path=r["path"], result=state, attempts=att, request_id=r["request_id"],
                error=f"{type(e).__name__}: {e}"[:300])


def main():
    os.makedirs(DATA, exist_ok=True)
    con = connect()
    with tx(con):
        con.execute("UPDATE pending_writes SET state='queued' WHERE state='writing'")  # crashed mid-cycle
    log("info", "writer.start", photos=PHOTOS)
    last_purge = 0
    while True:
        try:
            cycle(con)
            publish_pending(con)
            if time.time() - last_purge > 6 * 3600:
                purge_backups()
                last_purge = time.time()
        except Exception as e:  # keep the loop alive; healthz shows the outbox age growing if this repeats
            log("error", "writer.cycle", error=f"{type(e).__name__}: {e}"[:300])
        time.sleep(CYCLE_S)


if __name__ == "__main__":
    main()
