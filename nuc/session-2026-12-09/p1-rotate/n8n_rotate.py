"""Rotate N8N_ENCRYPTION_KEY on the PC (2026-12-09, P1-SEC-pc-old-env-backups-hold-every).
Writes a fresh 32-byte hex key into ai-stack/.env (one line, in place) and into the n8n
container's /home/node/.n8n/config (via stdin, never argv). Prints lengths only.
Safe only because n8n holds 0 stored credentials (checked with export:credentials 12-09)."""
import secrets, subprocess, sys, json
ENV = r"C:/Jasons New Site/www/ai-stack/.env"
key = secrets.token_hex(32)
with open(ENV, "r+", encoding="utf-8", newline="") as f:
    lines = f.read().split("\n")
    hits = [i for i, l in enumerate(lines) if l.startswith("N8N_ENCRYPTION_KEY=")]
    if len(hits) != 1:
        sys.exit(f"expected 1 N8N_ENCRYPTION_KEY line, found {len(hits)}")
    cr = "\r" if lines[hits[0]].endswith("\r") else ""
    lines[hits[0]] = "N8N_ENCRYPTION_KEY=" + key + cr
    f.seek(0); f.write("\n".join(lines)); f.truncate()
cfg = json.dumps({"encryptionKey": key}, indent="\t")
r = subprocess.run(["docker", "exec", "-i", "n8n", "sh", "-c", "cat > /home/node/.n8n/config"],
                   input=cfg.encode(), capture_output=True)
print("env line written, key length", len(key), "| config write rc", r.returncode)
