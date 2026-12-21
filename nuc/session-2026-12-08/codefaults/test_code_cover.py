"""test_code_cover.py - 2026-12-08 Code faults: "Not checked" instead of a free 100. Temp database (never tickets.db).
Run on the NUC from ~/nuc-homelab/bin: python3 test_code_cover.py
  - ticket_dirs: folder paths -> last 1-3 parts; files, URLs, wildcards and bare words ignored
  - code_check: no names -> nothing covered; a scanned file -> covered; a folder with a scanned file inside -> covered
  - in_dir: whole path parts only ("auth" folder does not match "oauth/x.py")
  - scoring: no coverage -> None; covered + clean -> 100; one HIGH open finding -> below 100"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path.home() / "nuc-homelab/bin"))
import sec_findings as sf  # noqa: E402

FAILS = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    ok or FAILS.append(name)


sf.DB = pathlib.Path(tempfile.mkdtemp()) / "t.db"
c = sf.db()
c.executemany("INSERT INTO code_cover VALUES (?,?,?,?,?)", [
    ("main.rs", "ai-stack/rust/auth/src/main.rs", "homelab-site", "2026-12-08", "daily semgrep"),
    ("todo_api.py", "todo_api.py", "learning-src", "2026-12-07", "daily semgrep")])
t = {"fields": {"Affected Files": "PC ai-stack/rust/auth (live), `todo_api.py`, https://x.y/z/w, logs/*.json, src"}}
check("ticket_dirs", sf.ticket_dirs(t) == {"ai-stack/rust/auth"})
check("in_dir whole parts", sf.in_dir("ai-stack/rust/auth/src/main.rs", "rust/auth") and not sf.in_dir("x/oauth/a.py", "auth"))
check("no names -> not covered", sf.code_check(c, set(), set())["covered"] == [])
cc = sf.code_check(c, {"todo_api.py", "gone.py"}, set())
check("file covered, other missing", cc["covered"] == ["todo_api.py"] and cc["missing"] == ["gone.py"] and cc["last"] == "2026-12-07")
cc = sf.code_check(c, set(), {"ai-stack/rust/auth", "sandbox/x"})
check("folder covered by a file inside", cc["covered"] == ["ai-stack/rust/auth"] and cc["missing"] == ["sandbox/x"])
check("curve: clean 100, one high lower", sf.curve(0) == 100 and sf.curve(sf.W["HIGH"]) < 100)
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
