"""jellyfin_grade_sync.py (2026-12-22): push photo grades into Jellyfin's own database through its API (NUC).

Ticket P2-UI-best-shots-photo-grades-f-look, "CHANGE 2026-12-21" (Jason: "why not load custom JSON ... serve from a
database"). No photo file is touched. Per photo item: CommunityRating = stars (A5 B4 C3 D2 F1), Tags + "Grade-<L>" and
"Subject-<name>" (old Grade-/Subject- tags replaced), LockedFields + "Tags" and LockData = true so a rescan keeps them.
S1 test 12-22: values survive a FullRefresh with replaceAllMetadata; 12.4 single-item GETs 404, so items are read via
/Items?ids=&Fields=... and the edited DTO is POSTed to /Items/{id}; "CommunityRating" is not a valid LockedFields
value (HTTP 400), LockData covers it.
Input: ~/jf-sync/grades.json ([{sha, rel, letter, score, subject}], rel = path under the Photos share; copied from the
PC's M:\\photo-convert\\grades.json). Items matched by path: Photos library /media/photos/<rel>; Best/Garden items are
symlinks under /media/photo-share/<Lib>/ whose host link target names the same /media/photos/<rel>.
Undo: before the first change to an item its original rating/tags/lock are appended to ~/jf-sync/grade-sync-orig.jsonl;
--undo puts them back. Idempotent: an item already showing the right stars + tags is skipped.
Run: ~/bin/pass run --env-file ~/jf-sync/jf.refs -- python3 jellyfin_grade_sync.py [--limit N] [--dry-run] [--undo]
Prints counts only (no titles or paths).
12-22 (Jason: grades + people "moved over" to Jellyfin): optional ~/jf-sync/photo-names.json ({rel: ["Person-Casey",
"Pet-Gambit", ...]}, exported from Phototag accepted+auto names, never "Unknown person") adds name tags; old Person-/Pet-
tags are replaced. POSTs run on WORKERS threads (single thread was ~4 items/s = 7 h for 78k).
"""
import argparse, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "http://127.0.0.1:8096"
STATE = os.path.expanduser("~/jf-sync")
GRADES = os.path.join(STATE, "grades.json")
NAMES = os.path.join(STATE, "photo-names.json")
OWN = ("Grade-", "Subject-", "Person-", "Pet-")
WORKERS = 4
ORIG = os.path.join(STATE, "grade-sync-orig.jsonl")
SHARE = os.path.expanduser("~/jf-photo-share")
STARS = {"A": 5, "B": 4, "C": 3, "D": 2, "F": 1}
FIELDS = ("Tags,LockedFields,Genres,Overview,ProviderIds,People,Studios,Taglines,DateCreated,PremiereDate,"
          "ProductionYear,SortName,OriginalTitle,Path")


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f'MediaBrowser Token="{os.environ["JELLYFIN_API_KEY"]}"',
                                          "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                t = r.read()
                return json.loads(t) if t else None
        except urllib.error.URLError:
            if attempt == 2:
                raise
            time.sleep(5)


def rel_of(path):
    """Container path of an item -> rel under the Photos share, or None."""
    if path.startswith("/media/photos/"):
        return path[len("/media/photos/"):]
    if path.startswith("/media/photo-share/"):
        host = os.path.join(SHARE, path[len("/media/photo-share/"):])
        try:
            tgt = os.readlink(host)
        except OSError:
            return None
        return tgt[len("/media/photos/"):] if tgt.startswith("/media/photos/") else None
    return None


def items(lib_id):
    start = 0
    while True:
        page = api("GET", f"/Items?ParentId={lib_id}&Recursive=true&IncludeItemTypes=Photo&Fields={FIELDS}"
                          f"&StartIndex={start}&Limit=500")
        yield from page["Items"]
        start += len(page["Items"])
        if not page["Items"] or start >= page["TotalRecordCount"]:
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="change at most N items (gate test)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--undo", action="store_true")
    a = ap.parse_args()
    if a.undo:
        return undo()
    grades = {g["rel"]: g for g in json.load(open(GRADES, encoding="utf-8"))}
    names = json.load(open(NAMES, encoding="utf-8")) if os.path.exists(NAMES) else {}
    libs = [v for v in api("GET", "/Library/VirtualFolders") if v["Name"] in ("Photos", "Best", "Garden")]
    origs = set()
    if os.path.exists(ORIG):
        origs = {json.loads(l)["id"] for l in open(ORIG, encoding="utf-8")}
    n = {"items": 0, "graded": 0, "changed": 0, "same": 0, "no_grade": 0, "named": 0, "errors": 0}
    lock, slots = threading.Lock(), threading.BoundedSemaphore(WORKERS * 8)
    t0 = time.time()

    def post(it, d, orig_f):
        try:
            with lock:
                if it["Id"] not in origs:
                    orig_f.write(json.dumps({"id": it["Id"], "rating": it.get("CommunityRating"),
                                             "tags": it.get("Tags") or [], "locked": it.get("LockedFields") or [],
                                             "lockdata": it.get("LockData")}) + "\n")
                    orig_f.flush(); origs.add(it["Id"])
            api("POST", f"/Items/{it['Id']}", d)
            with lock:
                n["changed"] += 1
        except Exception as e:
            with lock:
                n["errors"] += 1
                if n["errors"] <= 3:
                    print("error", type(e).__name__, str(e)[:120], flush=True)

    with open(ORIG, "a", encoding="utf-8") as orig_f, ThreadPoolExecutor(WORKERS) as pool:
        for lib in libs:
            for it in items(lib["ItemId"]):
                n["items"] += 1
                if n["items"] % 5000 == 0:
                    print(n, f"{round(time.time() - t0)} s", flush=True)
                rel = rel_of(it.get("Path") or "")
                g = grades.get(rel) if rel else None
                who = names.get(rel, []) if rel else []
                if not g and not who:
                    n["no_grade"] += 1
                    continue
                n["graded"] += bool(g); n["named"] += bool(who)
                keep = [t for t in (it.get("Tags") or []) if not t.startswith(OWN)]
                want_tags = keep + ([f"Grade-{g['letter']}", f"Subject-{g['subject']}"] if g else []) + who
                want_rating = STARS[g["letter"]] if g else it.get("CommunityRating")
                want_lock = sorted(set(it.get("LockedFields") or []) | {"Tags"})
                # LockedFields/LockData are not returned by the /Items list (gate test 12-22: a re-run wanted to change
                # all 50 again), so "already done" = stars + tags match; the lock was set together with them
                if it.get("CommunityRating") == want_rating and sorted(it.get("Tags") or []) == sorted(want_tags):
                    n["same"] += 1
                    continue
                if a.limit and n["changed"] >= a.limit:
                    continue
                if a.dry_run:
                    n["changed"] += 1
                    continue
                d = dict(it)
                d.update(CommunityRating=want_rating, Tags=want_tags, LockedFields=want_lock, LockData=True)
                slots.acquire()                       # bounded queue: page reads never run far ahead of the POSTs
                pool.submit(post, it, d, orig_f).add_done_callback(lambda _f: slots.release())
    print("done", n, f"{round(time.time() - t0)} s", "(dry run)" if a.dry_run else "", flush=True)


def undo():
    n = 0
    for line in open(ORIG, encoding="utf-8"):
        o = json.loads(line)
        cur = api("GET", f"/Items?ids={o['id']}&Fields={FIELDS}")["Items"]
        if not cur:
            continue
        d = dict(cur[0])
        d.update(CommunityRating=o["rating"], Tags=o["tags"], LockedFields=o["locked"], LockData=bool(o["lockdata"]))
        api("POST", f"/Items/{o['id']}", d)
        n += 1
    print("restored", n)


if __name__ == "__main__":
    sys.exit(main())
