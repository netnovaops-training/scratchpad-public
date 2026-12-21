"""run_all.py (2026-12-20): keep converting until the whole library is done ("keep going all the way through").

Runs webp_convert.py (photos, batches of 1000) or video_h264.py (videos, batches of 200) back to back.
After each batch: one line to M:\\photo-convert\\run-all-<kind>.log and a note on the ticket (via the NUC).
Photos depend on STAG: an empty batch while STAG is still running = wait 30 min and look again; an empty batch
after STAG has finished = done. Videos: an empty batch = done.
Usage: python run_all.py photos|videos [--after <log of the batch still running>]
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
WORK = r"M:\photo-convert"
TICKET = "P2-OPS-photos-convert-nas-photos-webp-videos"
KIND = {"photos": ("webp_convert.py", 1000), "videos": ("video_h264.py", 200)}


def last_json(path):
    try:
        lines = open(path, encoding="utf-8", errors="ignore").read().strip().splitlines()
        return json.loads(lines[-1]) if lines and lines[-1].startswith("{") else None
    except OSError:
        return None


def stag_running():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                          "Where-Object { $_.CommandLine -like '*stag.py*' }).Count"],
                         capture_output=True, text=True)
    return (out.stdout.strip() or "0") != "0"


def note(text):
    subprocess.run(["ssh", "server@100.64.0.10", f"cd ~/nuc-homelab && bin/tickets.py note {TICKET} '{text}'"],
                   capture_output=True, timeout=60)


def main():
    kind = sys.argv[1]
    script, size = KIND[kind]
    if "--after" in sys.argv:   # let the batch already running finish first
        wait_for = sys.argv[sys.argv.index("--after") + 1]
        while last_json(wait_for) is None:
            time.sleep(60)
    total_conv = total_saved = 0.0
    n = 0
    while True:
        n += 1
        log = os.path.join(WORK, f"run-all-{kind}-{n:03}.log")
        with open(log, "w", encoding="utf-8") as f:
            subprocess.run([PY, "-I", os.path.join(HERE, script), "--limit", str(size)], stdout=f, stderr=subprocess.STDOUT)
        res = last_json(log) or {}
        total_conv += res.get("converted", 0)
        total_saved += res.get("saved_gb", 0)
        line = f"{time.strftime('%F %T')} {kind} batch {n}: {json.dumps(res)} running total {int(total_conv)} converted, {total_saved:.2f} GB saved"
        open(os.path.join(WORK, f"run-all-{kind}.log"), "a", encoding="utf-8").write(line + "\n")
        if res.get("looked_at", 0):
            note(f"{kind} batch {n}: {res.get('converted')} converted, {res.get('saved_gb')} GB saved (run total {int(total_conv)}, {total_saved:.2f} GB)")
            continue
        if kind == "photos" and stag_running():
            time.sleep(1800)
            continue
        note(f"{kind} DONE: run total {int(total_conv)} converted, {total_saved:.2f} GB saved. People/animal photos wait for face naming.")
        break


if __name__ == "__main__":
    main()
