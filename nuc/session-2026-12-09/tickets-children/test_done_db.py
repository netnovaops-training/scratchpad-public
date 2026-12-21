"""test_done_db.py - P2-UI-tickets-children-lean K2 (2026-12-09): done_page's table + paging gives the same answer
as the old full read. Uses a temp database (DONE_DB) and a temp copy of DONE-LOG.md; the real sources are only read.
Run on the NUC: python3 test_done_db.py (from ~/learning-src)."""
import os, sys, json, shutil, tempfile, time, pathlib
from zoneinfo import ZoneInfo
tmp = tempfile.mkdtemp()
os.environ["DONE_DB"] = os.path.join(tmp, "t.db")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import done_page as d
TZ = ZoneInfo("America/New_York"); fails = []
def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name); ok or fails.append(name)
log = pathlib.Path(tmp) / "DONE-LOG.md"; shutil.copy(d.LOG, log); d.LOG = log
full = d.entries(TZ); key = lambda r: (r["date"], r["id"], r["title"], r["kind"])
t0 = time.time(); p = d.page_of(TZ); cold = time.time() - t0
check("counts match the full read", all(p[k] == full[k] for k in ("today", "week", "all", "items", "tasks")))
check("first page = 50 newest", [key(r) for r in p["rows"]] == [key(r) for r in full["rows"][:50]] and p["match"] == full["all"])
rows, off = [], 0
while True:
    pg = d.page_of(TZ, f"offset={off}&limit=200"); rows += pg["rows"]; off += 200
    if not pg["rows"]: break
check("all pages joined = full list, same order", [key(r) for r in rows] == [key(r) for r in full["rows"]])
t0 = time.time(); d.page_of(TZ); warm = time.time() - t0
check(f"no rebuild when nothing changed (cold {cold*1000:.0f} ms, warm {warm*1000:.0f} ms)", warm < cold)
for q in ("docker", "t1068", "caddy"):
    want = [r for r in full["rows"] if q in f"{r['id']} {r['title']} {r.get('where','')} {' '.join(r['tags'])}".lower()]
    got = d.page_of(TZ, f"q={q}&limit=200")
    check(f"search '{q}' = {len(want)} rows", got["match"] == len(want) and [key(r) for r in got["rows"]] == [key(r) for r in want[:200]])
for k in ("item", "task"):
    check(f"kind {k}", d.page_of(TZ, f"k={k}")["match"] == full[k + "s"])
check("bad args fall back to defaults", len(d.page_of(TZ, "offset=-5&limit=abc&k=<x>")["rows"]) == min(50, full["all"]))
check("limit capped at 200", len(d.page_of(TZ, "limit=99999")["rows"]) == min(200, full["all"]))
with open(log, "a", encoding="utf-8") as f: f.write("\n- 2099-01-01 | test-row-zz9 | test\n")
time.sleep(0.01)
check("a changed source rebuilds the table", d.page_of(TZ)["rows"][0]["title"] == "test-row-zz9")
r1, r2 = d.page_of(TZ, "order=random"), d.page_of(TZ, "order=random")
check("random: 50 rows, flagged, two picks differ", len(r1["rows"]) == min(50, r1["all"]) and r1["random"] and
      [x["title"] for x in r1["rows"]] != [x["title"] for x in r2["rows"]])
rk = d.page_of(TZ, "order=random&k=task&q=docker&limit=200")
check("random keeps the filter", all(x["kind"] == "task" and "docker" in (x["title"] + x["where"] + " ".join(x["tags"])).lower() for x in rk["rows"]))
check("sync_db (tickets.py db) returns the row count", d.sync_db() == d.page_of(TZ)["all"])
d.DB = pathlib.Path(tmp)   # a directory: sqlite cannot open it
check("database error falls back to the file read", d.page_of(TZ)["all"] == full["all"] + 1 and len(d.page_of(TZ, "order=random")["rows"]) == min(50, full["all"] + 1))
code, body, ct = d.handle_get("/api/done", TZ, "q=docker")
check("handle_get /api/done with query", code == 200 and json.loads(body)["match"] >= 0 and ct == "application/json")
check("handle_get /done page", d.handle_get("/done", TZ)[0] == 200)
shutil.rmtree(tmp)
print("ALL PASS" if not fails else f"{len(fails)} FAILED")
