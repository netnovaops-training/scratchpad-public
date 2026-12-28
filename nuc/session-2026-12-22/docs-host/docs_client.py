"""docs_client.py (12-22): send one document job to the best machine that answers. Laptop first (8 cores, OCR + tables), NUC second.
Each machine only accepts these jobs from this key (forced command), so the key can not be used for anything else."""
import base64, json, os, subprocess, time
KEY = os.environ.get("DOCS_KEY", os.path.expanduser("~/.ssh/laptop_docs")); KH = os.environ.get("DOCS_KNOWN", "")
HOSTS = {"laptop": ("USER@100.64.0.19", "22"), "nuc": ("server@100.64.0.10", "850")}
ORDER = {"pdf": ("nuc", "laptop"), "docx": ("nuc", "laptop")}   # small files: the NUC is always on and has no Wi-Fi hop; reading documents and AI: laptop first
DOWN = {}
def job(op, timeout=600, only=None, **kw):
    """Runs op on the first machine that answers; a machine that failed is skipped for 2 minutes. Raises ValueError with plain words."""
    err = "No document machine answered. Is the laptop or the NUC on?"
    for h in (only,) if only else ORDER.get(op, ("laptop", "nuc")):
        if time.time() < DOWN.get(h, 0): continue
        dest, port = HOSTS[h]
        cmd = ["ssh", "-T", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", "-o", "LogLevel=ERROR", "-p", port] + (["-o", f"UserKnownHostsFile={KH}"] if KH else []) + [dest, "job"]
        try: r = subprocess.run(cmd, input=json.dumps({"op": op, **kw}).encode() + b"\n", capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired: DOWN[h] = time.time() + 120; continue
        line = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
        try: j = json.loads(line[0])
        except ValueError: DOWN[h] = time.time() + 120; continue
        if j.get("ok"): return {**j, "machine": h}
        err = j.get("error", err)
        if op in ("embed", "ask", "ping"): continue
        if "failed" not in err and "did not answer" not in err: break
    raise ValueError(err)
def b64(b): return base64.b64encode(b).decode()
