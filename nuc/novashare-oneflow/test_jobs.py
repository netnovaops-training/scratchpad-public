"""test_jobs.py - proof for jobs.py (T1075 step 2). Run INSIDE the intake image (or any python 3.12 on Linux):

    docker run --rm --entrypoint python IMAGE test_jobs.py

Checks: stages advance from facts (document done when the file leaves consume, shelf done when the file is
there), never go back, the owner check (a stranger, a bad id and a missing job all give None), no paths or
owner in public(), held / duplicate / queued / unknown status end at once with no false "Filed", ETA uses the
guess under 5 jobs and the median after, the timed Jellyfin stage, old_jobs lists only, and two threads
polling at once never regress a job.
Variables: ROOT (throw-away folder), fails (FAIL count).
"""
import json
import os
import pathlib
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(tempfile.mkdtemp())
os.environ["INTAKE_JOBS"] = str(ROOT / "jobs")
os.environ["JELLYFIN_SCAN_SECS"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import jobs  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name)


consume = ROOT / "consume"
consume.mkdir()
doc = consume / "bill.pdf"
doc.write_text("x")

# 1. document: "Filed in Paperless" waits while the file sits in consume, done once it is gone
jid = jobs.create("jason", "document", "bill.pdf", 1, {"status": "filed", "path": str(doc)},
                  open_url=jobs.open_url_for("document", "bill.pdf", {"document": "https://paper.example/"}))
j = jobs.read(jid, "jason")
check("document still in consume = not done", j["stages"][-1]["state"] == "now" and not j["finished"])
pub = jobs.public(j)
check("public has no paths, no owner", "owner" not in pub and str(ROOT) not in json.dumps(pub))
check("public seconds_left is a number while running", isinstance(pub["seconds_left"], int))
check("paperless open url is a title search", pub["open_url"] == "https://paper.example/documents?title_content=bill")
doc.unlink()
j = jobs.read(jid, "jason")
check("document gone from consume = filed", j["stages"][-1]["state"] == "done" and j["finished"])
doc.write_text("back")                   # a fact flipping back must not regress a done stage
j = jobs.read(jid, "jason")
check("done stays done", j["stages"][-1]["state"] == "done")

# 2. owner check: a stranger, a bad id, a traversal id and a missing id all read as None
check("stranger gets None", jobs.read(jid, "robin") is None)
check("bad id gets None", jobs.read("../../etc/passwd", "jason") is None)
check("missing id gets None", jobs.read(jobs.new_id(), "jason") is None)
check("unmapped owners differ per email", jobs.owner_key(None, "a@x") != jobs.owner_key(None, "b@x"))
check("owner key holds no email", "a@x" not in jobs.owner_key(None, "a@x"))

# 3. ending cases: no false "Filed", no open link when kept
for res, kind, label in [({"status": "filed", "path": "/nope", "held": True}, "recipe", "held"),
                         ({"status": "error"}, "torrent", "error"),
                         ({"status": "weird-new"}, "document", "unknown status")]:
    k = jobs.read(jobs.create("jason", kind, "f", 1, res, open_url="https://x/", why="because"), "jason")
    check(f"{label}: ends at once, kept, no open link, why kept",
          k["finished"] and k["stages"][-1]["name"] == "Kept safe for review"
          and k["open_url"] is None and k["why"] == "because")
d = jobs.read(jobs.create("jason", "book", "b.epub", 1, {"status": "duplicate", "path": "/x"},
                          open_url="https://read/"), "jason")
check("duplicate: ends, says already there, keeps open link",
      d["finished"] and d["why"] == "Already in your library" and d["open_url"] == "https://read/")
q = jobs.read(jobs.create("jason", "torrent", "t", 1, {"status": "queued"}), "jason")
check("torrent queued: handed to the downloader", q["finished"] and q["stages"][-1]["name"] == "Handed to the downloader")

# 4. book shelf + video timed Jellyfin stage
shelf = ROOT / "shelf.epub"
b = jobs.read(jobs.create("jason", "book", "s.epub", 1, {"status": "filed", "path": str(shelf)}), "jason")
check("book not on shelf yet = now", b["stages"][-1]["state"] == "now")
shelf.write_text("x")
check("book on shelf = done", jobs.read(b["id"], "jason")["finished"])
vid = ROOT / "v.mkv"
vid.write_text("x")
vj = jobs.create("jason", "video", "v.mkv", 1, {"status": "filed", "path": str(vid)})
v = jobs.read(vj, "jason")
check("video placed, Jellyfin stage now", v["stages"][2]["state"] == "done" and v["stages"][3]["state"] == "now")
time.sleep(1.2)
check("Jellyfin stage done after scan time", jobs.read(vj, "jason")["finished"])

# 5. ETA: guess under 5 finished jobs of a kind, median after
jobs.JOBS_DIR.joinpath("x").mkdir(exist_ok=True)
check("eta guess for video with <5 jobs", jobs.eta_seconds("video") == 30.0)
for secs in (10, 20, 30, 40, 50):
    p = jobs.JOBS_DIR / f"{jobs.new_id()}.json"
    p.write_text(json.dumps({"id": "x", "owner": "j", "kind": "comic", "created": 100, "finished": 100 + secs,
                             "stages": []}))
check("eta = median of finished comics", jobs.eta_seconds("comic") == 30.0)

# 6. old_jobs lists only, deletes nothing
old = jobs.JOBS_DIR / f"{jobs.new_id()}.json"
old.write_text("{}")
os.utime(old, (time.time() - 8 * 86400,) * 2)
check("old_jobs finds the 8-day-old job", old in jobs.old_jobs())
check("old_jobs deleted nothing", old.exists())

# 6b. retire_old moves the old file into .old/, leaves a fresh one, and a second run moves nothing
fresh = jobs.JOBS_DIR / f"{jobs.new_id()}.json"
fresh.write_text("{}")
n1 = jobs.retire_old()
check("retire_old moved the 8-day-old job", n1 >= 1 and not old.exists()
      and (jobs.JOBS_DIR / ".old" / old.name).exists())
check("retire_old left the fresh job", fresh.exists())
check("retire_old second run moves 0", jobs.retire_old() == 0)
fresh.unlink()

# 7. concurrency: 8 threads polling while the fact flips must never leave the stage regressed
d2 = consume / "race.pdf"
d2.write_text("x")
rid = jobs.create("jason", "document", "race.pdf", 1, {"status": "filed", "path": str(d2)})
errs = []


def poll():
    for _ in range(50):
        try:
            jobs.read(rid, "jason")
        except Exception as e:  # noqa: BLE001
            errs.append(e)


ts = [threading.Thread(target=poll) for _ in range(8)]
for t in ts:
    t.start()
d2.unlink()
for t in ts:
    t.join()
final = jobs.read(rid, "jason")
check("no errors under 8 polling threads", not errs)
check("race job ends done, stays done", final["stages"][-1]["state"] == "done" and final["finished"])
check("no temp files left", not list(jobs.JOBS_DIR.glob(".job-*.tmp")))
check("stuck_count is 0 (nothing slow)", jobs.stuck_count() == 0)

print(f"{'OK' if not fails else 'FAILED'}: {fails} fail(s)")
sys.exit(1 if fails else 0)
