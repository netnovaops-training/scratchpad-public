"""Swap the literal NAS_HOMELAB_PASSWORD in PC ai-stack/.env for its Pass reference (2026-12-09).
Edits that one line in place; prints nothing secret."""
import sys
ENV = r"C:/Jasons New Site/www/ai-stack/.env"
REF = "NAS_HOMELAB_PASSWORD=pass://API keys/ai-stack NAS_HOMELAB_PASSWORD/password"
with open(ENV, "r+", encoding="utf-8", newline="") as f:
    lines = f.read().split("\n")
    hits = [i for i, l in enumerate(lines) if l.startswith("NAS_HOMELAB_PASSWORD=")]
    if len(hits) != 1:
        sys.exit(f"expected 1 line, found {len(hits)}")
    cr = "\r" if lines[hits[0]].endswith("\r") else ""
    lines[hits[0]] = REF + cr
    f.seek(0); f.write("\n".join(lines)); f.truncate()
print("line", hits[0] + 1, "now a pass ref")
