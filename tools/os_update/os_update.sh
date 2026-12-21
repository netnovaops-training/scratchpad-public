#!/usr/bin/env bash
# os_update.sh - OS patch + tidy run for the NUC and the Pi (ticket
# P1-SEC-patch-cve-watch-every-machine-container, part 5/9; autopilot 2026-12-07).
#
# What it does, in order:
#   0. waits (max 120 min, OS_UPDATE_HOLD_WAIT_MIN) while a /run/reboot-hold file exists, so an
#      apt upgrade that restarts Docker never cuts a running backup (2026-12-12; see step 0 below).
#      Test knobs: OS_UPDATE_HOLD_DIR, OS_UPDATE_HOLD_POLL (seconds), OS_UPDATE_TEST_WAIT=1 (wait in dry run).
#   1. apt: refresh lists, install every pending upgrade (keeps existing config files),
#      then `apt-get clean` (downloaded .deb cache only).
#   2. journal: vacuum to 30 days / 500 MB.
#   3. docker: prune DANGLING images older than 30 days only. Tagged images (all the
#      :before-<what> rollback tags) are never touched, so rollbacks stay possible.
#   4. reboot ONLY when /var/run/reboot-required exists and --reboot was given.
#      Before rebooting it runs the --pre-reboot command (NUC: maint_notice.py announce,
#      which saves the running-container list so after-boot can restart them).
#
# Modes:
#   (default) --dry-run   change nothing; works without root (apt-get -s simulates).
#   --apply               do it; must run as root (systemd timer, see README.md).
#
# Deliberately NOT done (decided 2026-12-07):
#   - /tmp cleaning: systemd-tmpfiles already ages /tmp (10 days on Ubuntu/Debian), and the
#     house rule is "never delete data / rm goes to trash"; a find -delete here would bypass it.
#   - apt autoremove: removes packages; left for a human.
#   - waiting for /mnt/vault: Jason 2026-12-06 - the vault disk may be unplugged; it is only
#     LOGGED (mounted / not mounted), never waited on and never an error.
#
# Exit codes: 0 ok, 1 an apt step failed, 2 bad arguments / not root for --apply,
# 3 another run holds the lock.
set -u
export DEBIAN_FRONTEND=noninteractive
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

MODE=dry
REBOOT=no
PRE_REBOOT=""
LOG="${OS_UPDATE_LOG:-/var/log/os-update.log}"

usage() { sed -n '2,33p' "$0"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) MODE=dry ;;
    --apply) MODE=apply ;;
    --reboot) REBOOT=yes ;;
    --pre-reboot) shift; PRE_REBOOT="${1:-}" ;;
    --log) shift; LOG="${1:-}" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

# A dry run by a normal user cannot write /var/log; log next to the user instead.
if [ "$MODE" = dry ] && [ ! -w "$(dirname "$LOG")" ]; then LOG="$HOME/os-update.dry.log"; fi
if [ "$MODE" = apply ] && [ "$(id -u)" -ne 0 ]; then echo "--apply needs root" >&2; exit 2; fi

log() { printf '%s %s [%s] %s\n' "$(date '+%F %T')" "$(hostname)" "$MODE" "$*" | tee -a "$LOG"; }

# One run at a time (a slow apt plus a manual run would fight over the dpkg lock).
# 2026-12-07: first version used /tmp/os-update.lock for everyone; after a user dry run,
# `sudo` failed "Permission denied" on it (fs.protected_regular blocks root from opening
# another user's file in sticky /tmp). Root now locks in /run/lock, a user in $HOME.
if [ "$(id -u)" -eq 0 ]; then LOCKFILE=/run/lock/os-update.lock; else LOCKFILE="$HOME/.os-update.lock"; fi
exec 9>"$LOCKFILE" || exit 3
flock -n 9 || { log "another os_update run holds $LOCKFILE; stopping"; exit 3; }

RC=0
log "start (reboot=$REBOOT)"

# Vault: log only, never wait (see header).
if [ -e /mnt/vault ]; then
  if mountpoint -q /mnt/vault; then log "vault: /mnt/vault mounted"; else log "vault: /mnt/vault NOT mounted (fine, not waited on)"; fi
fi

# --- 0. wait for running holds before apt (2026-12-12, P2-BAK-nightly-os-upgrade-restarted-docker-middle)
# WHY: 2026-12-12 03:00:27 this script's apt upgrade (containerd.io, docker-ce-cli) restarted Docker while
# kopia-vault.sh (cron 02:15) was still snapshotting; the job ended "permission denied ... docker.sock" and the
# SSD Kopia copy FAILED. kopia-vault's runtime grew from ~10 min (11-20) to ~45 min (12-07..12-11 ended
# 02:56-03:00:56), so every Mon/Wed/Sat 03:00 run was a coin flip. The reboot-hold files (~/bin/hold-reboot,
# /run/reboot-hold, added 12-09) already mark "a long job is running"; apt now waits for them too.
# Bounded: waits at most HOLD_WAIT_MIN (default 120) minutes, then patches anyway and logs it, so a stuck
# hold can delay security updates by 2 h at most, never block them. Only holds touched in the last 24 h count
# (same rule as the reboot step). Dry run only logs the holds, never waits.
HOLD_WAIT_MIN="${OS_UPDATE_HOLD_WAIT_MIN:-120}"
HOLD_DIR="${OS_UPDATE_HOLD_DIR:-/run/reboot-hold}"
holds_now() { find "$HOLD_DIR" -maxdepth 1 -type f -mmin -1440 -printf '%f ' 2>/dev/null; }
H=$(holds_now)
if [ -n "$H" ]; then
  if [ "$MODE" = apply ] || [ "${OS_UPDATE_TEST_WAIT:-}" = 1 ]; then
    log "apt: waiting for holds: $H(max $HOLD_WAIT_MIN min)"
    waited=0
    while [ -n "$(holds_now)" ] && [ "$waited" -lt "$HOLD_WAIT_MIN" ]; do sleep "${OS_UPDATE_HOLD_POLL:-60}"; waited=$((waited + 1)); done
    H=$(holds_now)
    if [ -n "$H" ]; then log "apt: holds still there after $waited min ($H); patching anyway"; else log "apt: holds cleared after $waited min"; fi
  else
    log "apt: holds present ($H); --apply would wait up to $HOLD_WAIT_MIN min"
  fi
fi

# --- 1. apt -------------------------------------------------------------------
if [ "$MODE" = apply ]; then
  apt-get update -q >>"$LOG" 2>&1 || { log "apt-get update FAILED"; RC=1; }
fi
# --with-new-pkgs: may INSTALL new dependencies, never REMOVES a package. Packages that
# would need a removal stay "kept back" (2026-12-07 Pi: 18 libcamera 0.7->0.8 / pipewire
# packages, soname change, not security) and are only logged; full-upgrade is a human call.
SIM=$(apt-get -s -o Debug::NoLocking=1 --with-new-pkgs upgrade 2>/dev/null)
PENDING=$(printf '%s
' "$SIM" | grep -c '^Inst ')
KEPT=$(printf '%s
' "$SIM" | grep -oE '[0-9]+ not upgraded' | grep -oE '^[0-9]+')
log "apt: $PENDING package(s) to upgrade, ${KEPT:-0} kept back (need full-upgrade, left for a human)"
printf '%s
' "$SIM" | grep '^Inst ' | sed 's/^/    /' >>"$LOG"
if [ "$MODE" = apply ] && [ "$PENDING" -gt 0 ]; then
  # --force-confold: keep Jason's edited config files (sshd, fstab-related, etc.) on upgrade.
  if apt-get -y -q -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold --with-new-pkgs upgrade >>"$LOG" 2>&1; then
    log "apt: upgrade ok"
  else
    log "apt: upgrade FAILED (see log above)"; RC=1
  fi
fi
CACHE=$(du -sh /var/cache/apt/archives 2>/dev/null | cut -f1)
if [ "$MODE" = apply ]; then apt-get clean && log "apt: cache cleaned (was $CACHE)"; else log "apt: would clean cache ($CACHE)"; fi

# --- 2. journal ---------------------------------------------------------------
JSIZE=$(journalctl --disk-usage 2>/dev/null | grep -oE '[0-9.]+[KMGT]' | tail -1)
if [ "$MODE" = apply ]; then
  journalctl --vacuum-time=30d --vacuum-size=500M >>"$LOG" 2>&1
  log "journal: vacuumed (was ${JSIZE:-?}, now $(journalctl --disk-usage 2>/dev/null | grep -oE '[0-9.]+[KMGT]' | tail -1))"
else
  log "journal: ${JSIZE:-? (needs root to read)}; would vacuum to 30 days / 500M"
fi

# --- 3. docker (dangling images only, 30+ days old) ---------------------------
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  DANG=$(docker image ls -q -f dangling=true | wc -l)
  if [ "$MODE" = apply ]; then
    docker image prune -f --filter "until=720h" >>"$LOG" 2>&1
    log "docker: dangling images $DANG before, $(docker image ls -q -f dangling=true | wc -l) after (only 30+ days old removed)"
  else
    log "docker: $DANG dangling image(s); would prune those older than 30 days (tagged images never)"
  fi
else
  log "docker: not reachable, skipped"
fi

# --- 4. reboot only if needed -------------------------------------------------
if [ -f /var/run/reboot-required ]; then
  WHY=$(tr '\n' ' ' </var/run/reboot-required.pkgs 2>/dev/null | cut -c1-200)
  # Reboot hold (2026-12-09, P2-OPS-nuc-reboot-hold-long-jobs): the 12-09 03:01 reboot killed a 12 h music
  # sort. A long job started through ~/bin/hold-reboot keeps a file in /run/reboot-hold; any file touched in
  # the last 24 h postpones the reboot (reboot-required stays, so the daily nuc-reboot-window takes it later).
  # A hold older than 24 h is ignored, so a crashed job can never block patching for good.
  HOLDS=$(find /run/reboot-hold -maxdepth 1 -type f -mmin -1440 -printf '%f ' 2>/dev/null)
  if [ -n "$HOLDS" ]; then
    log "reboot: REQUIRED by ${WHY:-?} but POSTPONED by reboot hold: $HOLDS"
    logger -t reboot-hold "os_update reboot postponed by: $HOLDS"
  elif [ "$MODE" = apply ] && [ "$REBOOT" = yes ] && [ "$RC" -eq 0 ]; then
    if [ -n "$PRE_REBOOT" ]; then log "pre-reboot: $PRE_REBOOT"; bash -c "$PRE_REBOOT" >>"$LOG" 2>&1 || log "pre-reboot hook failed (rebooting anyway)"; fi
    log "reboot: required by ${WHY:-?}; rebooting in 1 minute"
    shutdown -r +1 "os_update: kernel/library updates" >>"$LOG" 2>&1
  else
    log "reboot: REQUIRED by ${WHY:-?} but not done (mode=$MODE reboot=$REBOOT rc=$RC)"
  fi
else
  log "reboot: not needed"
fi

log "end rc=$RC"
exit "$RC"
