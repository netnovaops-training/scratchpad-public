#!/usr/bin/env python3
"""test_backup_status.py - checks every status word of backup_status.py against throwaway files in a temp folder.

Run on the NUC: python3 ~/learning-src/test_backup_status.py   (prints PASS/FAIL lines, exit 1 on any FAIL)
Never touches the real map or any backup: it points backup_status.MAP at a temp replication.toml.
OUTCOME: written 2026-12-02 (autopilot) with the per-copy ERROR guard; results in ticket
P2-API-backup-status-old-copy-map-line History.
"""
import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backup_status as B  # noqa: E402

fails = 0


def check(name, cond):
    """Print PASS/FAIL for one condition and count failures."""
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    fails += not cond


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    ok_log = d / "ok.log"; ok_log.write_text("x\n[..] snapshot done\n")
    bad_log = d / "bad.log"; bad_log.write_text("[..] snapshot FAILED: repo locked\n")
    empty_log = d / "empty.log"; empty_log.write_text("")
    old_log = d / "old.log"; old_log.write_text("done\n")
    t = time.time() - 50 * 3600
    os.utime(old_log, (t, t))
    repo = d / "r.git"
    subprocess.run(["git", "init", "-q", "--bare", str(repo)], check=True)

    check("log OK", B.status(f"log:{ok_log}", 26)[0] == "OK")
    check("log FAILED from last line", B.status(f"log:{bad_log}", 26)[0] == "FAILED")
    check("empty log is OK (no crash)", B.status(f"log:{empty_log}", 26)[0] == "OK")
    check("log OLD past limit", B.status(f"log:{old_log}", 26)[0] == "OLD")
    check("path MISSING", B.status(f"path:{d}/nope", 26)[0] == "MISSING")
    check("path OK for a fresh folder", B.status(f"path:{d}", 26)[0] == "OK")
    check("git with no commits is MISSING", B.status(f"git:{repo}", 168)[0] == "MISSING")
    check("none -> NONE", B.status("none", 0)[0] == "NONE")
    check("elsewhere -> ELSEWHERE", B.status("elsewhere", 26)[0] == "ELSEWHERE")

    m = d / "map.toml"
    m.write_text(f'[[dataset]]\nname = "a"\n  [[dataset.copy]]\n  where = "w"\n  check = "log:{ok_log}"\n'
                 '[[dataset]]\nname = "b"\n  [[dataset.copy]]\n  where = "no check key"\n')
    B.MAP = m
    buf = StringIO()
    with redirect_stdout(buf):
        rc = B.main()
    out = buf.getvalue()
    check("bad map entry -> ERROR line, run continues", "ERROR" in out and out.startswith("OK"))
    check("exit 1 when any copy faults", rc == 1)

print(f"{fails} failed")
sys.exit(1 if fails else 0)
