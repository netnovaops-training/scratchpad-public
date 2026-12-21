#!/usr/bin/env python3
"""test_tickets_v2.py - tests for tickets_v2 (parts, marks, resume, address, tree, badges, dupes, SQLite).

Usage: python3 test_tickets_v2.py LIB_DIR   (LIB_DIR holds tickets_lib.py + tickets_v2.py under test)
Runs on a throwaway TICKETS_REPO in /tmp, never the live ~/nuc-homelab. Prints PASS/FAIL per case; exit 1 on any FAIL.
"""
import importlib
import os
import pathlib
import sqlite3
import sys
import tempfile

tmp = pathlib.Path(tempfile.mkdtemp(prefix="tickets-v2-test-"))
os.environ["TICKETS_REPO"] = str(tmp)
sys.path.insert(0, sys.argv[1])
tl = importlib.import_module("tickets_lib")
tv = importlib.import_module("tickets_v2")
fails = 0


def check(label, ok):
    """Print PASS/FAIL for one case and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label)
    fails += 0 if ok else 1


a = tl.new("P1", "SEC", "Abyss owner PIN never works live", area="NUC")
b = tl.new("P2", "UI", "Abyss owner PIN does not work live on phone", area="NUC")
c = tl.new("P3", "OPS", "Weather containers restart forever", area="NUC")
before = tl.read(a)["text"]

# scaffold: three parts, Before/Mid/After, skills in life-cycle order
tv.scaffold(a)
ps = tv.parts(tl.read(a))
check("scaffold makes 3 parts", [p["phase"] for p in ps] == ["Before", "Mid", "After"])
check("Before skill is design", ps[0]["skills"] == ["/backend-design:design"])
check("After skills audit + security-review + code-review",
      ps[2]["skills"] == ["/backend-design:audit", "/security-review", "/code-review"])
check("old fields untouched", all(line in tl.read(a)["text"] for line in before.split("## History")[0].splitlines()))
try:
    tv.scaffold(a)
    check("scaffold twice refused", False)
except tl.TicketError:
    check("scaffold twice refused", True)

# UI skills
tv.scaffold(b)
pb = tv.parts(tl.read(b))
check("UI Before uses frontend + ui-ux skills", pb[0]["skills"] == ["/frontend-design:frontend-design",
                                                                   "/ui-ux-pro-max:design"])
check("UI After adds accessibility", "/better-accessibility" in pb[2]["skills"])

# add a Mid part: renumbered into phase order, total updates
tv.part_add(a, "Second build step", "Mid", "15m")
ps = tv.parts(tl.read(a))
check("part added in phase order", [p["phase"] for p in ps] == ["Before", "Mid", "Mid", "After"])
check("numbering 1..4 of 4", [(p["n"], p["of"]) for p in ps] == [(1, 4), (2, 4), (3, 4), (4, 4)])

# marks: five states, evidence required for finished/skipped/error
tv.part_mark(a, 1, "finished", "scope written")
tv.part_mark(a, 2, "started")
check("where = part 2 started", tv.where(tl.read(a)).startswith("part 2/4 Mid (started)"))
try:
    tv.part_mark(a, 2, "finished")
    check("finish without evidence refused", False)
except tl.TicketError:
    check("finish without evidence refused", True)
tv.part_mark(a, 3, "skipped", "not needed")
tv.part_mark(a, 2, "error", "test failed")
check("error part is where we are", tv.where(tl.read(a)).startswith("part 2/4 Mid (error)"))
check("history records part", "Part: (" in tl.read(a)["text"] and "2/4 error: test failed" in tl.read(a)["text"])

# address + tree
tv.set_address(a, "example.com > abyss > /api/owner-pin")
tv.set_address(b, "example.com>abyss")
check("address parsed", tv.address(tl.read(a)) == ["example.com", "abyss", "/api/owner-pin"])
tv.set_address(a, "example.com > abyss")
check("address replaced, not duplicated", tl.read(a)["text"].count("**Address:**") == 1)
tl.set_status(a, "In Progress")
lines = tv.render_tree(tv.tree(tl.all_tickets()))
check("tree has site node with count 2", "example.com (2)" in lines)
check("tree has no-address node", "(no address) (1)" in lines)
check("in-progress ticket ranked #1 with red shield", any(f"#1 🔴⚡🟠 {a}" in x for x in lines))

# badges
check("UI ticket blue shield, yellow bolt", tv.badges(tl.read(b)) == "🔵⚡🟡")

# dupes
d = tv.dupes(tl.all_tickets(), 0.5)
check("abyss PIN pair found as duplicate", any({x[1], x[2]} == {a, b} for x in d))
check("weather not paired", not any(c in (x[1], x[2]) for x in d))

# sqlite
n = tv.to_sqlite(str(tmp / "t.db"))
row = sqlite3.connect(str(tmp / "t.db")).execute("select parts_done, parts_total, security from tickets "
                                                 "where name=?", (a,)).fetchone()
check("sqlite rows", n == 3)
check("sqlite parts done 2/4 (finished + skipped), red", row == (2, 4, "red"))

# closed ticket shows green
tl.close(c, "test")
check("closed ticket green shield", tv.badges(tl.read(c)).startswith("🟢"))


# tags: state + kind
w = tl.new("P2", "NET", "Caddy tunnel config for the backup drive", area="NUC")
tw = tl.read(w)
check("kind tags: category first + keywords", tv.kind_tags(tw)[0] == "#connectivity" and "#backup" in tv.kind_tags(tw))
check("new ticket is #open", tv.state_tag(tw) == "#open")
tv.set_tags(w, ["#security", "design"])
check("stored tags win", tv.kind_tags(tl.read(w)) == ["#security", "#design"])
try:
    tv.set_tags(w, ["#nonsense"])
    check("non-standard tag refused", False)
except tl.TicketError:
    check("non-standard tag refused", True)
tl.set_status(w, "Blocked")
check("blocked state tag", tv.state_tag(tl.read(w)) == "#blocked")

# pending -> unfinished after 2 days; follow-up once per 2 days with part, missing, ETA
ta = tl.read(a)
day0 = tv.started_on(ta)
check("started_on found", day0 is not None)
import datetime as _dt
d1 = (_dt.date.fromisoformat(day0) + _dt.timedelta(days=1)).isoformat()
d2 = (_dt.date.fromisoformat(day0) + _dt.timedelta(days=2)).isoformat()
check("1 day in = #pending", tv.state_tag(ta, d1) == "#pending")
check("2 days in = #unfinished", tv.state_tag(ta, d2) == "#unfinished")
fu = tv.followups(write=False, today=d2)
check("follow-up due for the unfinished ticket", [n for n, _ in fu] == [a])
check("follow-up names part, missing and ETA", "now at part 2/4" in fu[0][1] and "Missing:" in fu[0][1] and "ETA" in fu[0][1])

# progress: 2 of 4 parts (finished + skipped) = 50% yellow; closed = green 100
pr = tv.progress(tl.read(a))
check("progress 2/4 = 50 yellow", (pr["done"], pr["total"], pr["pct"], pr["color"]) == (2, 4, 50, "yellow"))
check("closed ticket 100 green", tv.progress(tl.read(c))["color"] == "green")
check("no parts = 0 of 1 red", tv.progress(tl.read(w)) == {"done": 0, "total": 1, "pct": 0, "color": "red"})

# tech / app / machine / severity tags (evidence only)
h = tl.new("P1", "OPS", "Hermes crash in the gateway job", env="NUC",
           files="~/hermes/app/main.py, ~/hermes/run.sh, docker-compose.yml",
           issue="python3 main.py exits 127; the hermes container restarts")
th = tl.read(h)
g = tv.tag_groups(th)
check("tech: python first, then bash or docker", g["tech"][0] == "#python" and len(g["tech"]) == 2)
check("app: hermes found", "#hermes" in g["app"])
check("machine from env", g["machine"] == ["#nuc"])
check("severity from priority", g["severity"] == ["#high"])
e = tl.new("P3", "DOC", "Write down the plan", env="PI")
ge = tv.tag_groups(tl.read(e))
check("no evidence -> no tech, no app", ge["tech"] == [] and ge["app"] == [])
check("Pi 5 env -> #pi", ge["machine"] == ["#pi"])
tv.set_address(e, "example.com > abyss > /new")
check("site address gives the app tag first", tv.app_tags(tl.read(e))[0] == "#abyss")
tv.set_address(e, "example.com > / (home)")
check("home address gives no empty tag", "#" not in tv.app_tags(tl.read(e)))
check("tags() = state + severity + kind + tech + app + machine", tv.tags(th)[:2] == ["#open", "#high"])

# 1-10 scores
check("SEC P1 security score 9", tv.sec_score(tl.read(a)) == 9)
check("non-SEC with #security tag uses risk table", tv.sec_score(tl.read(w)) == 5)   # P2 NET, stored #security
check("plain P3 DOC security 1", tv.sec_score(tl.read(e)) == 1)
check("closed security 0 (done)", tv.sec_score(tl.read(c)) == 0)
check("priority: P1 started 1 day = 8+1", tv.pri_score(tl.read(a), d1) == 9)
check("priority: P1 unfinished = 8+2", tv.pri_score(tl.read(a), d2) == 10)
check("priority: P2 blocked = 5-1", tv.pri_score(tl.read(w)) == 4)

print(f"{'ALL PASS' if not fails else str(fails) + ' FAILED'} ({tmp})")
sys.exit(1 if fails else 0)
