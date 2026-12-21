#!/usr/bin/env python3
"""test_todo_steps.py - checks todo_steps.py on a temp copy of a tiny list; never touches the real TODO-ALL.md.

    python3 test_todo_steps.py      prints one PASS/FAIL line per check and exits 1 on any FAIL
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = """# To do
## NUC
### P
#### S
- [ ] **T0001** [P1][30m][automation][necessary][easy] First item
  Do: something
  Done: 2026-01-01
- [ ] **T0002** [P2][1h][docs][necessary][easy] Second item
  Do: other
- [x] **T0003** [P2][1h][docs][necessary][easy] Closed item
  Steps: a | b
  Step: 1/2 a
"""
fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


def run(env, *args):
    r = subprocess.run([sys.executable, str(HERE / "todo_steps.py"), *args], env=env,
                       capture_output=True, text=True)
    return r.returncode, r.stdout


with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "TODO-ALL.md"
    f.write_text(SAMPLE, encoding="utf-8")
    env = dict(os.environ, TODO_FILE=str(f), TODO_LOCK=str(Path(d) / "lock"))

    rc, out = run(env, "done", "T0002")
    check("done with no Step line refuses", rc == 1 and "no Step line" in out and f.read_text() == SAMPLE)

    rc, out = run(env, "set", "T0001", "write parser |  | add filter | add button")
    t = f.read_text()
    check("set writes Steps + Step 1/3 (empty part dropped)",
          rc == 0 and "  Steps: write parser | add filter | add button" in t and "  Step: 1/3 write parser" in t)
    check("set puts lines before Done:", t.index("Step: 1/3") < t.index("Done: 2026-01-01"))
    check("set leaves a backup", any(p.name.startswith("TODO-ALL.md.bak-steps-") for p in Path(d).iterdir()))

    rc, out = run(env, "done", "T0001", "--dry")
    check("dry run changes nothing", rc == 0 and f.read_text() == t)

    rc, out = run(env, "done", "T0001", "--by", "qwen local", "--note", "parser built")
    t = f.read_text()
    check("done moves to 2/3 with next text", "  Step: 2/3 add filter" in t and "Step: 1/3" not in t)
    check("Left off names step, who, note", "step 1/3 done (by qwen local): parser built" in t)

    run(env, "done", "T0001")
    run(env, "done", "T0001")
    t = f.read_text()
    check("last step -> done 3/3", "  Step: done 3/3" in t and t.count("Left off:") == 1)
    rc, out = run(env, "done", "T0001")
    check("done after the last step refuses", rc == 1 and "already done" in out and f.read_text() == t)

    rc, out = run(env, "set", "T0002", " | ".join(str(i) for i in range(13)))
    check("more than 12 steps refused", rc == 1 and "Steps:" not in f.read_text().split("T0002")[1].split("T0003")[0])

    rc, out = run(env, "done", "T9999")
    check("unknown item refused", rc == 1 and "no such item" in out)

    run(env, "set", "T0002", "only one")
    rc, out = run(env, "small", "--json")
    check("small lists open items with open steps only (T0002, not done T0001, not closed T0003)",
          rc == 0 and '"T0002"' in out and '"T0001"' not in out and '"T0003"' not in out)

    f.write_text(SAMPLE.replace("Do: other", "Do: other\n  Step: two of four"), encoding="utf-8")
    before = f.read_text()
    rc, out = run(env, "done", "T0002")
    check("unparseable Step line refused, file unchanged", rc == 1 and "does not parse" in out and f.read_text() == before)

    import importlib.util
    spec = importlib.util.spec_from_file_location("todo_steps", HERE / "todo_steps.py")
    ts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ts)
    b = ts.mark_done(["  Steps: a | b", "  Step: 1/2 a"], by="x;rm -rf /", today="2026-11-21")
    check("--by is cleaned to plain words", "  Left off: 2026-11-21 step 1/2 done (by xrm -rf ): " not in b
          and any(l.startswith("  Left off: 2026-11-21 step 1/2 done (by xrm -rf )") for l in b))

    # T0069 step 3: restore() = the page's Undo of one tick
    before = ["  Steps: a | b", "  Step: 1/2 a", "  Left off: 2026-11-20 old note"]
    raw = ts.raw_lines(before)
    after = ts.mark_done(list(before), by="jason", today="2026-11-21")
    new = ts.raw_lines(after)["step"]
    back = ts.restore(list(after), raw["step"], raw["left"], new)
    check("restore gives back the exact old lines", back == before)
    mid = ["  Steps: a | b", "  Step: 1/2 a", "  Left off: x", "  Review: later line"]
    ticked = ts.mark_done(list(mid), today="2026-11-21")
    check("tick keeps Step/Left off in place (not moved below Review)",
          ticked[1].startswith("  Step: 2/2") and ticked[2].startswith("  Left off:") and ticked[3] == mid[3])
    check("undo after tick gives back the same order",
          ts.restore(list(ticked), "1/2 a", "x", "2/2 b") == mid)
    first = ts.mark_done(["  Steps: a | b", "  Step: 1/2 a"], today="2026-11-21")
    undone = ts.restore(list(first), "1/2 a", "", "2/2 b")
    check("restore with no old Left off removes the line", undone == ["  Steps: a | b", "  Step: 1/2 a"])
    twice = ts.mark_done(list(after), today="2026-11-21")
    try:
        ts.restore(list(twice), raw["step"], raw["left"], new)
        check("stale undo (ticked again since) refused", False)
    except ValueError:
        check("stale undo (ticked again since) refused", True)
    try:
        ts.restore(list(after), "<script>", "", new)
        check("restore refuses a Step value that does not parse", False)
    except ValueError:
        check("restore refuses a Step value that does not parse", True)

print("%d failed" % fails)
sys.exit(1 if fails else 0)
