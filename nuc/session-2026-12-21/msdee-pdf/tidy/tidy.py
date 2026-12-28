"""Print list tidy-up (12-22, ticket P1-OPS-print-dammit-pi-clears-old-things). Runs inside the app every 10 min.

Jason 12-21: every item is saved to the SSD first, then leaves the print list after 2 HOURS. "Saved" = processed
(OCR/searchable), noted (log line), downloadable, shareable, findable in Find my papers, and part of that person's
memory. Never remove an item until all of that is confirmed. 12-22: "Live tonight".

An item leaves the list only when ALL of these hold:
  1. idle 2 h: not converting/printing/sending, and its newest time (added / sent / done) is 2 h old
  2. findable + downloadable + shareable: Find's index (/papers/papers.db) has the paper that came from it
     (Paperless file name ends "-<first 6 of id>.<ext>"), status indexed, with at least one page of words
  3. memory: a PDF is in Mom's Hermes (NUC pull + PC loader write its id to /data/hermes-done.txt);
     a photo has its words in Find (Ask about my papers searches Find), since the Hermes loader takes PDFs only
Then: the print-list file + page pictures MOVE to /papers/cleared/<id>/ on the SSD (never deleted), the card leaves
queue.json under the app's own lock, and one line goes to /data/tidy.jsonl (who, what, where it went).
Failed cards (nothing was made, so nothing to find) leave after 2 h too; their file also moves to /papers/cleared.
Items that wait show why in /data/tidy-wait.json (Jason's card can read it).
"""
import json
import shutil
import sqlite3
import threading
import time
from pathlib import Path

PAPERS = Path("/papers")
CLEARED = PAPERS / "cleared"
IDLE = 2 * 3600
BUSY = {"converting", "printing", "sending"}
EVERY = 600


def _db():
    return sqlite3.connect(f"file:{PAPERS / 'papers.db'}?mode=ro", uri=True, timeout=10)


def _found(c, it):
    """(file_id, pages_with_words) of the indexed paper made from this print-list item, or (None, 0)."""
    tag = f"%-{it['id'][:6]}.%"
    r = c.execute("select id from files where name like ? and status in ('shrunk grey','original') order by id desc",
                  (tag,)).fetchone()
    if not r:
        return None, 0
    n = c.execute("select count(*) from pages where file_id=? and chars > 20", (r[0],)).fetchone()[0]
    return r[0], n


def check(app, now=None):
    """Return (remove, wait): lists of (item, reason/where). Read-only."""
    now = now or time.time()
    done = set((app.DATA / "hermes-done.txt").read_text().split()) if (app.DATA / "hermes-done.txt").exists() else set()
    rem, wait = [], []
    c = _db()
    try:
        for it in app.load():
            age = now - max(it.get("added", 0), it.get("sent", 0) or 0, it.get("done", 0) or 0)
            if it.get("status") in BUSY or age < IDLE:
                continue
            if it.get("status") == "failed":
                rem.append((it, "failed card (nothing to keep)"))
                continue
            fid, words = _found(c, it)
            if not fid:
                wait.append((it, "not in Find yet"))
            elif not words:
                wait.append((it, "no words read yet"))
            elif it.get("ext") == "pdf" and it["id"] not in done:
                wait.append((it, "not in memory yet"))
            else:
                rem.append((it, f"Find paper {fid}"))
    finally:
        c.close()
    return rem, wait


def run_once(app):
    rem, wait = check(app)
    gone = []
    for it, why in rem:
        dest = CLEARED / it["id"]
        dest.mkdir(parents=True, exist_ok=True)
        with app.LOCK:   # same lock as every other queue write
            q = app.load()
            cur = next((x for x in q if x["id"] == it["id"]), None)
            if not cur or cur.get("status") in BUSY:
                continue
            for f in list(app.FILES.glob(f"{it['id']}.*")) + list(app.THUMBS.glob(f"{it['id']}*")):
                shutil.move(str(f), str(dest / f.name))
            app.save([x for x in q if x["id"] != it["id"]])
        (dest / "card.json").write_text(json.dumps(cur))
        gone.append(it["id"])
        with open(app.DATA / "tidy.jsonl", "a") as f:
            f.write(json.dumps({"at": int(time.time()), "id": it["id"], "name": it.get("name"), "by": it.get("by"),
                                "status": it.get("status"), "went": why, "kept_at": str(dest)}) + "\n")
    (app.DATA / "tidy-wait.json").write_text(json.dumps(
        [{"id": it["id"], "name": it.get("name"), "by": it.get("by"), "why": why} for it, why in wait]))
    return gone, wait


def start(app):
    def loop():
        time.sleep(60)
        while True:
            try:
                run_once(app)
            except Exception as e:  # noqa: BLE001  never stop the app; try again next round
                print("tidy:", type(e).__name__, e, flush=True)
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True, name="tidy").start()
