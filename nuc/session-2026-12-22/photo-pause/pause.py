"""pause.py (2026-12-22, Jason: "Restart and pause photos"): stop photo TAGGING only. Each program is matched by its own command line before it is stopped. Converting, NSFW review and the photo websites stay on."""
import datetime, pathlib, psutil, subprocess
W = [("index_phone_after.ps1", "indexer chain"), (r"phototag\index_all.ps1", "indexer batches"), (r"phototag\index_after.ps1", "indexer follow-up"), ("stag_watchdog.ps1", "STAG watchdog")]
S = [("stag-run-library.cmd", "STAG"), ("stag.py --prefix st", "STAG")]
log = pathlib.Path(__file__).with_name("pause.log"); say = lambda t: (print(t), log.open("a", encoding="utf-8").write(f"{datetime.datetime.now():%F %T} {t}\n"))   # noqa: E731
say(subprocess.run(["schtasks", "/change", "/tn", "Photos nightly convert", "/disable"], capture_output=True, text=True).stdout.strip())
def stop(L):
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if p.info["name"].lower().startswith(("bash", "claude")) or "pause.py" in c: continue
        for w, n in L:
            if w in c and p.info["name"].lower() in ("powershell.exe", "pwsh.exe", "cmd.exe", "python.exe"):
                try: p.terminate(); say(f"stopped {n} pid {p.pid} ({p.info['name']})")
                except psutil.Error as e: say(f"{n} pid {p.pid}: {type(e).__name__}")
                break
stop(W)
for c in subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=60).stdout.split():
    if c.startswith("phototag-indexer-run-"): say("stopping container " + subprocess.run(["docker", "stop", "-t", "30", c], capture_output=True, text=True, timeout=90).stdout.strip())
stop(S)
