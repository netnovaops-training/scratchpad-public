#!/usr/bin/env bash
# kopia-nuc.sh - back up the NUC's home folder into the SAME Kopia repository KopiaUI uses on the PC
# (\\192.168.1.68\Computer backup), so all versions live in one place (Jason, 2026-11-15).
#
# HOW: the NUC user cannot mount the NAS share (no sudo), but Docker can: volume `nas_computer_backup`
# (CIFS, same NAS login as the Paperless volumes). The NUC's own static /usr/bin/kopia (0.23.1, same as
# KopiaUI) runs inside a throwaway container that sees the share at /repo and the home folder read-only.
# Snapshots show in KopiaUI as server@nuc:/data/home-server.
# PASSWORD: the repository password is read from Proton Pass ("Keys" / "KapiaUi repository", same entry the Pi kopia_setup.sh uses,
# field password) at run time, passed to the container as an environment variable, never printed.
# Usage: kopia-nuc.sh setup   (once: connect + ignore rules)   |   kopia-nuc.sh   (snapshot; cron nightly)
#        kopia-nuc.sh k <kopia command>   (hand use, e.g. k snapshot list /data/home-server)
#
# WHEN: NUC cron 01:30, after backup-meta.sh (01:20) and config_export.py (01:25), which fill
# ~/.backup-meta so this snapshot carries the crontabs and root scripts; root's vault-backup (00:01)
# writes the docker dumps this script saves second.
#
# WHAT IT WRITES (all paths on the NUC):
#   NAS Kopia repo   server@nuc:/data/home-server        the whole home folder, minus the setup ignores
#                    server@nuc:/data/vault-docker-latest newest /mnt/vault/backups/docker/<date> folder
#   ~/kopia-nuc.log  one line per step: "done", "FAILED", "STALE" or "no dated folder"
#   ~/kopia-nuc.alert only on a problem; nuc_alert_mail.py (05:20) emails it and trashes it
#
# VARIABLES
#   KOPIA_NUC_LOG    env, optional: log file for a test run. Default /home/user/kopia-nuc.log
#   KOPIA_NUC_ALERT  env, optional: alert file for a test run. Default /home/user/kopia-nuc.alert
#   KOPIA_NUC_TODAY  env, optional: pretend "today" (YYYY-MM-DD) to test the STALE check. Default UTC date
#   LOG, ALERT       the two files above, after the env defaults are applied
#   CFG              ~/.config/kopia-nuc: Kopia repository.config, cache and logs (mode 700)
#   KOPIA_PASSWORD   repository password from Proton Pass; exported only so `docker run -e` passes it
#                    into the container. Never printed or logged
#   LATEST           newest /mnt/vault/backups/docker/YYYY-MM-DD folder, or empty if there is none
#   TODAY            the date LATEST must match; vault-backup names its folder with the UTC date at 00:01
#   msg              the one log/alert line being written (local to each branch)
#   line, code       (inside nightly_failed) the script line and exit code that tripped the ERR trap
#
# FUNCTIONS
#   nightly_failed LINE CODE   ERR trap for the nightly run: FAILED log line + alert note
#   k ARGS...                  run the NUC's kopia binary in a throwaway caddy:latest container with the
#                              NAS share at /repo, CFG at /cfg and the home folder read-only at /data/home-server
#
# EXIT: 0 when the home snapshot worked (dump-snapshot and STALE problems only alert, they do not fail
# the run); non-zero, with a FAILED line and an alert, when the Pass read or the home snapshot fails.
set -Eeuo pipefail
# T0013 (2026-11-19 autopilot): loud failure for the nightly run. BEFORE: with plain `set -e` a failed Pass
# read or a failed home snapshot just stopped the script: no FAILED line in kopia-nuc.log and no alert, so a
# missed night looked the same as a quiet log. NOW: an ERR trap (-E so it also fires inside k()) writes a
# FAILED line to the log and a note to ~/kopia-nuc.alert, which nuc_alert_mail.py (cron 05:20) emails and
# trashes. Only the nightly mode sets the trap; `setup` and hand `k` runs fail on screen as before.
# The docker-dumps part below keeps its own if/else handling (an ERR trap does not fire in an if condition).
# LOG/ALERT can be pointed elsewhere for a test run (KOPIA_NUC_LOG / KOPIA_NUC_ALERT); cron uses the defaults.
LOG="${KOPIA_NUC_LOG:-/home/user/kopia-nuc.log}"
ALERT="${KOPIA_NUC_ALERT:-/home/user/kopia-nuc.alert}"
nightly_failed() {
  local line=$1 code=$2 msg
  msg="[$(date '+%F %T')] kopia home snapshot FAILED (kopia-nuc.sh line $line, exit $code)"
  echo "$msg" >> "$LOG"
  printf '%s\nNo NUC home snapshot reached the NAS Kopia repo tonight. See %s and ~/.config/kopia-nuc/logs.\n' "$msg" "$LOG" >> "$ALERT"
}
case "${1:-}" in setup|k) ;; *) trap 'nightly_failed $LINENO $?' ERR ;; esac
CFG=/home/user/.config/kopia-nuc
mkdir -p -m 700 "$CFG"
KOPIA_PASSWORD="$(/home/user/bin/pass item view --vault-name "Keys" --item-title "KapiaUi repository" --field password)"
export KOPIA_PASSWORD
k() {
  docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
    -v /usr/bin/kopia:/kopia:ro -v nas_computer_backup:/repo -v "$CFG":/cfg \
    -v /home/user:/data/home-server:ro --entrypoint /kopia caddy:latest \
    --config-file=/cfg/repository.config --log-dir=/cfg/logs "$@"
}
if [ "${1:-}" = setup ]; then
  k repository connect filesystem --path=/repo --cache-directory=/cfg/cache --override-hostname=nuc --override-username=server
  k policy set /data/home-server \
    --add-ignore 'node_modules' --add-ignore 'target' --add-ignore '.cache' --add-ignore '__pycache__' \
    --add-ignore '/frigate-media' --add-ignore '/deps-job' --add-ignore '/build' \
    --add-ignore '/_retired-garden-2026-10-25' --add-ignore '/nuc-homelab/logging/data' \
    --add-ignore '/restore-staging' --add-ignore '*.log'
  exit 0
fi
# Hand use (T0012, 2026-11-18): ~/bin/kopia-nuc.sh k <kopia command>, e.g. k snapshot list /data/home-server; k ls -l <id>/nuc-homelab/auth-data
if [ "${1:-}" = k ]; then shift; k "$@"; exit $?; fi
k snapshot create /data/home-server --description "nightly $(date +%F)"
echo "[$(date '+%F %T')] kopia snapshot done" >> "$LOG"
trap - ERR   # home snapshot is safe; failures below are logged by their own if/else

# T0004 step 2 (2026-11-18 autopilot): the docker volume + database dumps that root's vault-backup
# writes at 00:01 to /mnt/vault/backups/docker/<date> lived ONLY on the NUC SSD (lose the NUC = lose
# gitea_data, garden_db_data, homebox, kuma...). Snapshot the newest day's folder into the NAS
# repo too. It is mounted at a FIXED path (/data/vault-docker-latest) so Kopia keeps one source with
# a version history instead of a new source per date. About 17 GB a day; Kopia dedups the rest.
# A failure here is logged and does not undo the home snapshot above.
# OUTCOME 2026-11-18: first run tested by hand (see T0004 Review line).
LATEST=$(ls -1d /mnt/vault/backups/docker/20??-??-?? 2>/dev/null | tail -1 || true)
if [ -n "$LATEST" ] && [ -d "$LATEST" ]; then
  if docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
      -v /usr/bin/kopia:/kopia:ro -v nas_computer_backup:/repo -v "$CFG":/cfg \
      -v "$LATEST":/data/vault-docker-latest:ro --entrypoint /kopia caddy:latest \
      --config-file=/cfg/repository.config --log-dir=/cfg/logs \
      snapshot create /data/vault-docker-latest --description "docker dumps $(basename "$LATEST")"; then
    echo "[$(date '+%F %T')] kopia docker-dumps snapshot done ($(basename "$LATEST"))" >> "$LOG"
  else
    # 2026-11-19 (Jason said go): a failed dumps snapshot also goes to $ALERT, so nuc_alert_mail.py (05:20)
    # emails it like a home-snapshot failure. BEFORE: only this log line, so nobody was told.
    msg="[$(date '+%F %T')] kopia docker-dumps snapshot FAILED ($(basename "$LATEST"))"
    echo "$msg" >> "$LOG"
    printf '%s\nThe docker volume/database dumps did not reach the NAS Kopia repo tonight. See %s.\n' "$msg" "$LOG" >> "$ALERT"
  fi
else
  # No dated folder = root's vault-backup (00:01) did not run, so there are no dumps to save: alert too.
  msg="[$(date '+%F %T')] kopia docker-dumps: no dated folder under /mnt/vault/backups/docker"
  echo "$msg" >> "$LOG"
  printf '%s\nroot vault-backup (00:01) wrote no dumps tonight.\n' "$msg" >> "$ALERT"
fi

# T0004 (2026-11-21): stale-dumps alert. FOUND: root's crontab was replaced on 11-19 ~15:00 UTC and lost its
# vault-backup (00:01) and vault-camera-sync (*/5) lines; for two nights this script quietly re-snapshotted the
# 11-19 dumps and logged "done (2026-11-19)", so nobody was told. NOW: vault-backup names its folder with the
# UTC date it starts (00:01), the same day as this 01:30 run, so any newest folder that is not today's date
# means it did not run: alert. KOPIA_NUC_TODAY overrides "today" for a test run only; cron uses the real date.
TODAY="${KOPIA_NUC_TODAY:-$(date -u +%F)}"
if [ -n "$LATEST" ] && [ "$(basename "$LATEST")" != "$TODAY" ]; then
  msg="[$(date '+%F %T')] kopia docker-dumps STALE: newest dumps are $(basename "$LATEST"), not $TODAY"
  echo "$msg" >> "$LOG"
  printf '%s\nroot vault-backup (00:01) did not write tonight'"'"'s dumps. Check: sudo crontab -l (needs the vault-backup line) and /mnt/vault/backups/backup.log.\n' "$msg" >> "$ALERT"
fi
