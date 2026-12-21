"""pd_to_hermes.py (2026-12-03): Print Dammit -> Hermes shared memories. Runs on the PC (Task Scheduler, every 30 min).

Jason 12-03: Hermes should remember what Mom prints, and "share them, as I may need to help her".
1. Pulls new memories from Mom's Pi (pat) THROUGH the NUC (pat only trusts the NUC's Tailscale address):
   ssh server@100.64.0.10 curl http://100.64.0.17:8790/api/memories?since=<last>
   Each memory = one page the skills made: title + the number-checked facts + to-dos (never the whole document).
2. Mom's Hermes memory (user5@example.com): one fact per page (kind "papers", source "print-dammit").
3. Jason's Hermes memory (user3@example.com and user1@example.com): ONE rolling fact "Mom's papers (latest)" with the
   newest 25 summaries, so his always-loaded index grows by one line only; Hermes recalls the detail on demand.
Writes go through Hermes' own MemoryStore (docker exec -i hermes python -), same as load_github_facts.py.
State: %LOCALAPPDATA%\\print-dammit\\hermes-last.json (last timestamp + recent list). Prints counts only.
Usage: python pd_to_hermes.py [--dry-run]       Status: written + tested 2026-12-03.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

NUC = "server@100.64.0.10"
PAT = "http://100.64.0.17:8790"
MOM, JASONS = "user5@example.com", ["user3@example.com", "user1@example.com"]
STATE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "print-dammit" / "hermes-last.json"

LOADER = r'''
import json, os, sys
sys.path.insert(0, "/app")
from shared.memory import MemoryStore
job = json.load(sys.stdin)
root = os.environ.get("HERMES_MEMORY_ROOT", "/memory")
mom = MemoryStore(root, job["mom"], "Mom")
for m in job["new"]:
    mom.remember(m["summary"], m["body"], kind="papers", source="print-dammit")
for email in job["jasons"]:
    MemoryStore(root, email, "Jason").remember(
        "Mom's papers (latest)", job["rolling"], kind="family", source="print-dammit")
print(f"saved {len(job['new'])} for Mom, rolling fact for {len(job['jasons'])} Jason store(s)")
'''


def main():
    dry = "--dry-run" in sys.argv
    st = json.loads(STATE.read_text()) if STATE.exists() else {"last": 0, "recent": []}
    out = subprocess.run(["ssh", "-o", "BatchMode=yes", NUC,
                          f"curl -s -m 20 -H 'X-Auth-Email: user1@example.com' '{PAT}/api/memories?since={st['last']}'"],
                         capture_output=True, text=True, timeout=60)
    try:
        new = json.loads(out.stdout or "[]")
    except ValueError:
        sys.exit(f"bad answer from pat (rc {out.returncode})")
    if not new:
        return print("nothing new")
    for m in new:   # date the summary so the same title on two days stays two facts
        from datetime import datetime
        m["summary"] = f"{m['summary']} ({datetime.fromtimestamp(m['at']).strftime('%Y-%m-%d')})"[:110]
    recent = ([f"- {m['summary']}: {m['body'].splitlines()[0] if m['body'] else ''}"[:200] for m in new]
              + st["recent"])[:25]
    rolling = ("What Mom (user5@example.com) printed lately through Print Dammit, newest first. Her full notes are "
               "in her own Hermes memory (kind 'papers').\n" + "\n".join(recent))
    if dry:
        return print(f"{len(new)} new; rolling fact would have {len(recent)} lines")
    r = subprocess.run(["docker", "exec", "-i", "hermes", "python", "-c", LOADER],
                       input=json.dumps({"mom": MOM, "jasons": JASONS, "new": new, "rolling": rolling}),
                       capture_output=True, text=True, timeout=120)
    print(r.stdout.strip() or r.stderr.strip()[-300:])
    if r.returncode == 0:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"last": max(m["at"] for m in new), "recent": recent}))


if __name__ == "__main__":
    main()
