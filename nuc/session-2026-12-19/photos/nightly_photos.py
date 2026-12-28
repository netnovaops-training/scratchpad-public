"""nightly_photos.py (2026-12-20, Jason: new photos become WebP, videos H.264, nothing left behind).

Windows task "Photos nightly convert" at 01:53, after the NUC moves Novashare photos/videos to NAS Photos at 00:47.
  1. STAG over the library (stag-run-library.cmd): photos already tagged are skipped, so only new ones are read.
  3. (12-20) embed_keywords.py: STAG tags written into kept JPG/PNG without people/animals.
  2. Then, side by side: run_all.py photos (WebP, batches of 1000) and run_all.py videos (H.264, batches of 200).
     Each stops at its first empty batch. Originals go to _originals-holding; the 03:17 purge deletes them after 7 days.
A step whose program is already running (a long first pass, or last night's run) is skipped, never started twice.
Log: M:\\photo-convert\\nightly.log."""
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = r"M:\tools\stag-venv\Scripts\python.exe"
STAG = r"M:\tools\stag-run-library.cmd"
LOG = r"M:\photo-convert\nightly.log"


ALERT = r"M:\photo-convert\nightly.alert"


def say(msg, bad=False):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%F %T')} {msg}\n")
    if bad:   # 12-21 audit: a failed step leaves a file to notice, not only a log line
        with open(ALERT, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} {msg}\n")


def running(word):
    """True when a python process command line names `word` (stag.py, run_all.py photos, ...)."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
                          "ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"],
                         capture_output=True, text=True).stdout
    me = str(os.getpid())
    if any(word in line for line in out.splitlines() if line.split(" ", 1)[0] != me):
        return True
    if word == "stag.py":   # 12-21 audit: log mtime missed a hand-started STAG (NTFS does not refresh mtime while
        try:                # the file is held open); its cmd >> redirect locks the log, so a refused append = running
            open(r"M:\tools\stag-library.log", "a").close()
        except PermissionError:
            return True
    # 12-21: this task runs non-elevated, so it cannot read the command line of an elevated python (a long run
    # started by hand): 01:53 started a second converter beside a running one. Fallback = its log is fresh.
    import glob
    logs = {"stag.py": [r"M:\tools\stag-library.log"],
            "run_all.py photos": glob.glob(r"M:\photo-convert\run-all-photos*.log"),
            "run_all.py videos": glob.glob(r"M:\photo-convert\run-all-videos*.log"),
            "embed_keywords.py": glob.glob(r"M:\photo-convert\embed-*.log")}.get(word, [])
    newest = max((os.path.getmtime(f) for f in logs if os.path.exists(f)), default=0)
    return time.time() - newest < 30 * 60


def main():
    say("start")
    if running("stag.py"):
        say("STAG already running: not started again")
    else:
        r = subprocess.run(["cmd", "/c", STAG])
        say(f"STAG done, exit {r.returncode}", bad=r.returncode != 0)
    procs = []
    for kind in ("photos", "videos"):
        if running(f"run_all.py {kind}"):
            say(f"{kind}: already running")
            continue
        procs.append((kind, subprocess.Popen([PY, "-I", os.path.join(HERE, "run_all.py"), kind])))
    for kind, p in procs:
        rc = p.wait(); say(f"{kind}: done, exit {rc}", bad=rc != 0)
    # 12-20: then tags INTO the photos the converter left as JPG/PNG (no people/animals; those wait for Jason)
    EMB = r"D:\scratchpad\nuc\session-2026-12-20\photos\embed_keywords.py"
    if running("embed_keywords.py"):
        say("embed: already running")
    else:
        r = subprocess.run([PY, "-I", EMB, "--limit", "100000"])
        say(f"embed: done, exit {r.returncode}", bad=r.returncode != 0)
    say("end")


if __name__ == "__main__":
    main()
