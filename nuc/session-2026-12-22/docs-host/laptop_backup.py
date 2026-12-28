"""laptop_backup.py (12-22, PC scheduled task, nightly): copy the career files and Hermes' memory to the laptop.
One file per weekday (Mon..Sun), so seven days are kept and nothing is ever deleted. The laptop disk is BitLocker encrypted; the script
refuses to send when it is not, because Mom's files are in here. Each copy is checked by SHA-256 on the laptop.
Restore: tar -xzf career-Tue.tgz  |  hermes: docker run --rm -i -v ai-stack_hermes_memory:/m alpine tar -xzf - -C /m < hermes-memory-Tue.tgz"""
import base64, datetime as dt, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
LAP = "USER@100.64.0.19"; DEST = "C:/Projects/backup"; LOG = Path(__file__).with_name("laptop_backup.log"); NW = 0x08000000
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "LogLevel=ERROR"]
JOBS = {"career": SSH + ["-p", "850", "server@100.64.0.10", "tar -C /home/user -czf - career-kb career-kb-mom career-packs"],
        "hermes-memory": ["docker", "run", "--rm", "-v", "ai-stack_hermes_memory:/m:ro", "alpine", "tar", "-C", "/m", "-czf", "-", "."]}
def ps(cmd):
    e = base64.b64encode(("$ProgressPreference='SilentlyContinue';" + cmd).encode("utf-16le")).decode()
    r = subprocess.run(SSH + ["-p", "22", LAP, "powershell -NoProfile -EncodedCommand " + e], capture_output=True, text=True, timeout=120, creationflags=NW)
    return r.stdout.strip()
def main():
    if ps("[string](Get-BitLockerVolume C:).ProtectionStatus") != "On": raise RuntimeError("laptop is off, or its disk is not encrypted")
    ps("New-Item -ItemType Directory -Force C:/Projects/backup | Out-Null"); day = dt.date.today().strftime("%a"); out = {}
    for name, cmd in JOBS.items():
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / f"{name}-{day}.tgz"
            with f.open("wb") as h: subprocess.run(cmd, stdout=h, stderr=subprocess.PIPE, timeout=900, check=True, creationflags=NW)
            if f.stat().st_size < 1000: raise RuntimeError(f"{name}: the copy is empty")
            subprocess.run(["tar", "-tzf", f.name], cwd=td, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, creationflags=NW)
            subprocess.run(["scp", "-q", "-P", "22", "-o", "BatchMode=yes", str(f), f"{LAP}:{DEST}/new.part"], check=True, timeout=900, creationflags=NW)
            want = hashlib.sha256(f.read_bytes()).hexdigest()
            got = ps(f"$h=(Get-FileHash {DEST}/new.part).Hash.ToLower(); if ($h -eq '{want}') {{ Move-Item -Force {DEST}/new.part {DEST}/{f.name} }}; $h")
            if got != want: raise RuntimeError(f"{name}: checksum differs")
            out[f.name] = f.stat().st_size
    return out
if __name__ == "__main__":
    try: r = {"ok": True, "files": main()}
    except Exception as e: r = {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    line = json.dumps({"at": dt.datetime.now().isoformat(timespec="seconds"), **r}); LOG.open("a", encoding="utf-8").write(line + "\n"); print(line)
    last = [json.loads(x)["ok"] for x in LOG.read_text(encoding="utf-8").splitlines()[-3:]]
    if len(last) == 3 and not any(last):   # one night with the laptop off is normal; three in a row is mailed with the other career alerts
        subprocess.run(SSH + ["-p", "850", "server@100.64.0.10", "echo 'The nightly copy to the laptop failed 3 times in a row. Is the laptop on? Log: PC docs-host/laptop_backup.log' >> ~/career.alert"], timeout=60, creationflags=NW)
    sys.exit(not r["ok"])
