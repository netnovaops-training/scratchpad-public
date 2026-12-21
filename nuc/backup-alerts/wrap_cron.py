"""wrap_cron.py - put ~/bin/jobrun.sh NAME in front of the six backup cron lines (P2-BAK-alert-backup-skipped-fails).

Reads the current crontab on stdin, writes the new one on stdout. Each job line must match exactly
once, or the script exits 1 and writes nothing (so a crontab that drifted is never half-changed).
Already-wrapped lines are left alone (safe to re-run). Backup of the old crontab:
~/archive/2026-12-04/crontab.before-backup-alerts (restore: crontab that-file).
"""
import sys

JOBS = ["drive-sync", "kopia-nuc", "pi-backup-pull", "kopia-vault", "vault-mirror", "sqlite-dump"]
src = sys.stdin.read().splitlines()
out = []
hits = {j: 0 for j in JOBS}
for line in src:
    new = line
    if not line.lstrip().startswith("#"):
        for j in JOBS:
            cmd = f"/home/user/bin/{j}.sh"
            if cmd in line and "jobrun.sh" not in line:
                new = line.replace(cmd, f"/home/user/bin/jobrun.sh {j} {cmd}", 1)
                hits[j] += 1
            elif cmd in line:
                hits[j] += 1
    out.append(new)
bad = {j: n for j, n in hits.items() if n != 1}
if bad:
    sys.stderr.write(f"wrap_cron.py: expected exactly one line per job, got {bad}\n")
    sys.exit(1)
sys.stdout.write("\n".join(out) + "\n")
