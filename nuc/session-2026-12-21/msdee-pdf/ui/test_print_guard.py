"""Unit tests for print_guard (lp, cancel and the page counter are fakes: nothing prints). Run where pikepdf is."""
import json, sys, tempfile, time, types
from pathlib import Path
import pikepdf
tmp = Path(tempfile.mkdtemp())
calls = []
app = types.ModuleType("__main__")
app.DATA, app.PRN = tmp, "TEST"
def run(*cmd, timeout=15):
    calls.append(cmd)
    return (0, f"request id is TEST-{len(calls)} (1 file(s))") if cmd[0] == "lp" else (0, "")
app.run = run
app.mailq = types.SimpleNamespace(JASON={"j@x"})
sys.modules["__main__"] = app
import print_guard as g
g.counter = lambda: 100
g._job_state = lambda job: (False, "")
def pdf(n, name):
    p = pikepdf.new()
    for _ in range(n): p.add_blank_page(page_size=(612, 792))
    f = tmp / name; p.save(f); return f
ok = []
def check(label, cond): ok.append(cond); print(("PASS " if cond else "FAIL ") + label)
def refused(fn):
    try: fn(); return None
    except g.Refused as e: return e
# 1 raw jpeg is converted to a 1-page pdf; garbage refused; truncated pdf refused
jpg = tmp / "a.jpg"
jpg.write_bytes(bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffc0000b080064004b01011100ffd9"))
r = g.order("m@x", jpg, "photo"); check("jpeg -> 1 sheet", r["sheets"] == 1 and len(pikepdf.open(tmp / "print-tmp" / f"print-{r['order']}.pdf").pages) == 1)
junk = tmp / "j.bin"; junk.write_bytes(b"PK\x03\x04junk"); check("zip refused 415", refused(lambda: g.order("m@x", junk, "z")).code == 415)
bad = tmp / "b.pdf"; bad.write_bytes(b"%PDF-1.7\nbroken"); check("broken pdf refused 422", refused(lambda: g.order("m@x", bad, "b")).code == 422)
# 2 ranges
p3 = pdf(3, "three.pdf")
check("range past end refused", refused(lambda: g.order("m@x", p3, "t", rng="2-5")).code == 422)
check("range 3-2 refused", refused(lambda: g.order("m@x", p3, "t", rng="3-2")).code == 422)
check("range 0 refused", refused(lambda: g.order("m@x", p3, "t", rng="0")).code == 422)
# 3 per-page counts land in place
r = g.order("m@x", p3, "t", per_page={"1": 3, "2": 0, "3": 1})
check("per-page 3+0+1 = 4 pages", r["pages"] == 4 and len(pikepdf.open(tmp / "print-tmp" / f"print-{r['order']}.pdf").pages) == 4)
# 4 double tap
n0 = sum(1 for c in calls if c[0] == "lp"); r2 = g.order("m@x", p3, "t", per_page={"1": 3, "2": 0, "3": 1})
check("double tap = one lp", r2.get("already_sent") and sum(1 for c in calls if c[0] == "lp") == n0)
# 5 limits: 5 straight, 6 asks, 21 refused, 20 with token ok, tampered/reused token refused
p1 = pdf(1, "one.pdf")
check("5 sheets straight through", g.order("m@x", p1, "o", copies=5)["sheets"] == 5)
e = refused(lambda: g.order("m@x", p1, "o", copies=6)); check("6 sheets asks (409 + token)", e.code == 409 and e.extra.get("token"))
check("21 sheets refused", refused(lambda: g.order("m@x", p1, "o", copies=21)).code == 422)
e = refused(lambda: g.order("m@x", pdf(4, "four.pdf"), "f", copies=5)); tok = e.extra["token"]
check("20 sheets with token sent", g.order("m@x", tmp / "four.pdf", "f", copies=5, confirm=tok)["sheets"] == 20)
g._recent.clear()
check("reused token asks again", refused(lambda: g.order("m@x", tmp / "four.pdf", "f", copies=5, confirm=tok)).code == 409)
e = refused(lambda: g.order("m@x", p1, "o", copies=7)); t2 = e.extra["token"]
check("token for 7 can't print 8", refused(lambda: g.order("m@x", p1, "o", copies=8, confirm=t2)).code == 409)
check("expired token asks again", refused(lambda: g.order("m@x", p1, "o", copies=7, confirm="1." + t2.split(".")[1])).code == 409)
check("copies collate when > 1", any("collate=true" in c for c in calls if c[0] == "lp"))
# 6 watcher: +3 cancels, +2 doesn't
g.time.sleep = lambda s: None
seq = iter([104, 104])
g.counter = lambda: next(seq, 104); calls.clear(); g._job_state = lambda j: (True, "")
g._watch("w1", 7, 1, 100, "w"); check("runaway: 1 sheet expected, 4 seen -> cancel", any(c[0] == "cancel" for c in calls))
calls.clear(); g.counter = lambda: 102; g._job_state = lambda j: (False, "")
g._watch("w2", 8, 0 + 1, 100, "w"); check("seen = expected+1 does not cancel", not any(c[0] == "cancel" for c in calls))
calls.clear(); g.counter = lambda: 100; g._job_state = lambda j: (True, "job-stopped, filter-failed")
g._watch("w3", 9, 1, 100, "w"); check("filter-failed cancels", any(c[0] == "cancel" for c in calls))
print("ALL PASS" if all(ok) else f"{ok.count(False)} FAILED")
