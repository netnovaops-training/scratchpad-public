"""Phototag follow-up index run: photos until 0 new, then NSFW rescreen, then videos.

Python copy of index_after.ps1 (12-22): PowerShell would not start on the PC (WMI hang), and
the 17:31-18:13 process loss killed both PowerShell index loops. Each indexer batch ends with
the kNN auto_assign. index.lock is flock-based, so a dead holder frees it; while locked, wait 5 min.
"""
import re, subprocess, time
PT = r"C:\Jasons New Site\www\phototag\pt-compose.cmd"
LOG = r"M:\phototag\data\logs\index-all.log"


def log(m):
    open(LOG, "a", encoding="utf-8").write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} after.py {m}\n")


def run(*args):
    while True:
        p = subprocess.run(["cmd", "/c", PT, "--profile", "jobs", "run", "--rm", "indexer", *args],
                           capture_output=True, text=True, errors="replace")
        out = " ".join(l for l in (p.stdout + p.stderr).splitlines()
                       if re.search(r"index\.done|rescreen\.done|index\.locked|Traceback", l))
        log(f"{' '.join(args)} {out[:300]}")
        if "index.locked" in out:
            time.sleep(300); continue
        return out


log("start")
for i in range(100):
    out = run("--limit", "2000")
    if '"indexed": 0,' in out:
        break
    if "index.done" not in out:
        time.sleep(300)
run("--rescreen")
run("--videos")
log("finished")
