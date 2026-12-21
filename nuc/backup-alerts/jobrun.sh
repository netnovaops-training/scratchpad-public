#!/usr/bin/env bash
# jobrun.sh - run one backup job and report its result to an Uptime Kuma push monitor.
#
# Usage (cron):  ~/bin/jobrun.sh NAME ~/bin/some-job.sh [args...] >> ~/some-job.log 2>&1
#
# Why (P2-BAK-alert-backup-skipped-fails, 2026-12-04 autopilot): every backup script only wrote
# "done" or "FAILED"/"skipped" to its own log. Proof it mattered: /mnt/vault was not mounted after the
# 12-03 reboot, and kopia-vault.sh + vault-mirror.sh logged "/mnt/vault not mounted; skipped" and
# exited 1 with nobody told. Now each job pushes to its own Kuma push monitor:
#   exit 0      -> status=up
#   exit != 0   -> status=down, msg "exit N"  (Kuma alerts Telegram (Jason) at once)
#   no push at all (cron dead, NUC off, script hung) -> Kuma goes down after the monitor interval
#     (26 h for nightly jobs, 3 h for the hourly drive-sync), which catches the silent cases too.
#
# The push token lives in ~/.kuma-push/NAME (mode 600, one line). It is never printed or logged:
# curl output goes to /dev/null. (It is in curl's argv for the second the push takes; it can only mark
# this one monitor up/down on a loopback-only service, so that is accepted.) No token file -> the job still runs,
# nothing is pushed (so a missing token can never break a backup).
# A failed push (Kuma down) never changes the job's exit code; it only writes one line to stderr.
# Kuma listens on 127.0.0.1:3001 (loopback only; no new open port).
set -u
name="${1:?usage: jobrun.sh NAME command [args...]}"; shift
[ "$#" -gt 0 ] || { echo "jobrun.sh: no command given" >&2; exit 2; }

"$@"
rc=$?

tokfile="$HOME/.kuma-push/$name"
if [ -r "$tokfile" ]; then
  tok="$(head -n1 "$tokfile" | tr -cd 'A-Za-z0-9')"
  if [ "$rc" -eq 0 ]; then st=up; msg=OK; else st=down; msg="exit%20$rc"; fi
  curl -fsS -m 15 -o /dev/null "http://127.0.0.1:3001/api/push/${tok}?status=${st}&msg=${msg}&ping=" \
    || echo "[$(date '+%F %T')] jobrun.sh: Kuma push for $name failed (job exit $rc)" >&2
fi
exit "$rc"
