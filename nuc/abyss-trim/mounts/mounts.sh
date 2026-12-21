#!/bin/sh
# mounts.sh (2026-11-24, Abyss step 3 "Find"): keep the PC and Pi folders mounted READ-ONLY under $ROOT.
#
#   PC: kernel SMB (cifs) mounts of the read-only shares made by D:\scratchpad\tools\pc_share_nucreader.ps1,
#       user nucreader over Tailscale. Options: ro + 0444/0555 + nosuid,nodev,noexec; "soft" with a 10 s echo so a
#       sleeping PC errors out instead of hanging forever. The password comes ONLY from the environment
#       (PC_NUCREADER_PASS, from Proton Pass via ~/bin/dc) and reaches mount.cifs as its PASSWD variable: it is
#       never on a command line (ps), in a file or in a log.
#   Pi: rclone SFTP mount, --read-only, its own key (~/.ssh/abyss-pi-reader on the NUC); the Pi's authorized_keys
#       line forces "sftp-server -R" (read-only) from the NUC's address only. Host key pinned (known_hosts file).
#
# Every MOUNT_EVERY seconds: a share whose host answers on its port and is not mounted gets mounted; one whose host
# stops answering twice in a row is lazily unmounted, so Abyss sees "not mounted" = "offline" (never a hang).
# On stop (SIGTERM) everything is unmounted, so no dead mount is left on the host.
# Verified in the sandbox abyssfind-sb (2026-11-24): see ../README-FIND.md.
# 2026-11-24 live fix: call mount.cifs DIRECTLY. Alpine's `mount` is busybox: when mount.cifs failed (it needs
# CAP_DAC_OVERRIDE, see compose) busybox retried with its own cifs code, which ignores PASSWD, so every minute four
# password-less logins reached the PC and Windows locked nucreader out (NT_STATUS_ACCOUNT_LOCKED_OUT, threshold 10).
# A refused login (mount error(13)) now pauses all PC tries for PC_AUTH_BACKOFF seconds.
set -u
ROOT=${ROOT:-/mnt/remote}
EVERY=${MOUNT_EVERY:-60}
PC_HOST=${PC_HOST:-}
PC_USER=${PC_USER:-nucreader}
PC_SHARES=${PC_SHARES:-}            # "documents=NucRead-Documents downloads=NucRead-Downloads ..."
PC_AUTH_BACKOFF=${PC_AUTH_BACKOFF:-1800}   # seconds without PC tries after a refused login (lockout guard)
PI_HOST=${PI_HOST:-}
PI_PORT=${PI_PORT:-22}
PI_USER=${PI_USER:-}
PI_DIRS=${PI_DIRS:-}                # "downloads=/mnt/downloads ..."
HTTP_SHARES=${HTTP_SHARES:-}        # "sharedrive=http://100.64.0.11:8790/ ..." (read-only HTTP file servers)
PI_KEY=${PI_KEY:-/run/keys/pi_reader}
PI_KNOWN=${PI_KNOWN:-/run/keys/pi_known_hosts}

log() { echo "abyss-mounts: $*"; }
mounted() { awk -v p="$1" '$5 == p {f=1} END {exit !f}' /proc/self/mountinfo; }
# Port check with a hard 3 s limit (busybox nc: -z scan, -w timeout).
up() { timeout 4 nc -z -w 3 "$1" "$2" >/dev/null 2>&1; }

miss() {   # miss <key> -> prints the new miss count
  f=/tmp/miss.$1; n=$(( $(cat "$f" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$f"; echo "$n"
}
hit() { rm -f "/tmp/miss.$1"; }

pc_cycle() {
  [ -n "$PC_HOST" ] && [ -n "$PC_SHARES" ] || return 0
  if [ -z "${PC_NUCREADER_PASS:-}" ]; then
    [ -f /tmp/pc_nopass ] || log "PC: no PC_NUCREADER_PASS in the environment; PC sources stay offline"
    touch /tmp/pc_nopass; return 0
  fi
  if [ -f /tmp/pc_authfail ] && [ $(( $(date +%s) - $(cat /tmp/pc_authfail) )) -lt "$PC_AUTH_BACKOFF" ]; then
    return 0
  fi
  if up "$PC_HOST" 445; then pc_up=1; hit pc; else pc_up=0; n=$(miss pc); fi
  for pair in $PC_SHARES; do
    name=${pair%%=*}; share=${pair#*=}; d=$ROOT/pc/$name
    mkdir -p "$d"
    if [ "$pc_up" = 1 ]; then
      if ! mounted "$d"; then
        if PASSWD="$PC_NUCREADER_PASS" mount.cifs "//$PC_HOST/$share" "$d" -o \
            "ro,username=$PC_USER,vers=3.1.1,seal,uid=1000,gid=1000,file_mode=0444,dir_mode=0555,noserverino,soft,echo_interval=10,actimeo=30,nosuid,nodev,noexec" \
            >/tmp/pc_mount.err 2>&1; then
          log "PC $name mounted (read-only)"
        else
          log "PC $name mount failed: $(head -c 200 /tmp/pc_mount.err | tr -d '\n')"
          if grep -q 'error(13)' /tmp/pc_mount.err; then   # bad login: stop before Windows locks the account
            date +%s > /tmp/pc_authfail
            log "PC: login refused; no PC mount tries for ${PC_AUTH_BACKOFF}s (Windows locks nucreader after 10 bad tries)"
            return 0
          fi
        fi
      fi
    elif mounted "$d" && [ "${n:-0}" -ge 2 ]; then
      umount -l "$d" && log "PC $name offline: unmounted"
    fi
  done
}

# NAS photos (2026-11-24 live swap): the Synology Photos library, mounted here rather than as a docker CIFS volume so
# that a missing login (or the NAS being down) leaves Find's nas-photos "offline" instead of stopping Abyss.
# NAS_PHOTOS_SHARE = share/sub/path on NAS_HOST; login from NAS_PHOTOS_USER/NAS_PHOTOS_PASS (Pass via ~/bin/dc).
# Audit 2026-11-24 #28: "seal" = SMB3 encryption on the wire, like the PC mounts. Untested against the NAS: the NAS
# photos mount is not configured live (NAS_PHOTOS_SHARE empty, 11-24); if DSM refuses it, the log says "mount failed".
# OUTCOME 2026-11-24 later: live with NAS_PHOTOS_SHARE=AbyssPhotos/Photos (user abyss-photos-ro, ro bind share, see
# ../README-FIND.md "Photos login: LIVE"): vers=3.0 + seal mounted fine, "NAS photos mounted (read-only)".
nas_cycle() {
  [ -n "${NAS_HOST:-}" ] && [ -n "${NAS_PHOTOS_SHARE:-}" ] || return 0
  if [ -z "${NAS_PHOTOS_USER:-}" ] || [ -z "${NAS_PHOTOS_PASS:-}" ]; then
    [ -f /tmp/nas_nopass ] || log "NAS photos: no login in the environment; nas-photos stays offline"
    touch /tmp/nas_nopass; return 0
  fi
  d=$ROOT/nas/photos
  mkdir -p "$d"
  if up "$NAS_HOST" 445; then
    hit nas
    if ! mounted "$d"; then
      if PASSWD="$NAS_PHOTOS_PASS" mount.cifs "//$NAS_HOST/$NAS_PHOTOS_SHARE" "$d" -o \
          "ro,username=$NAS_PHOTOS_USER,vers=3.0,seal,uid=1000,gid=1000,file_mode=0444,dir_mode=0555,noserverino,soft,echo_interval=10,actimeo=30,nosuid,nodev,noexec" \
          >/tmp/nas_mount.err 2>&1; then
        log "NAS photos mounted (read-only)"
      else
        log "NAS photos mount failed: $(head -c 200 /tmp/nas_mount.err | tr -d '\n')"
      fi
    fi
  elif mounted "$d" && [ "$(miss nas)" -ge 2 ]; then
    umount -l "$d" && log "NAS photos offline: unmounted"
  fi
}

pi_cycle() {
  [ -n "$PI_HOST" ] && [ -n "$PI_USER" ] && [ -n "$PI_DIRS" ] || return 0
  if up "$PI_HOST" "$PI_PORT"; then pi_up=1; hit pi; else pi_up=0; n=$(miss pi); fi
  for pair in $PI_DIRS; do
    name=${pair%%=*}; dir=${pair#*=}; d=$ROOT/pi/$name; pidf=/tmp/rclone.$name.pid
    mkdir -p "$d"
    if [ "$pi_up" = 1 ]; then
      if ! mounted "$d"; then
        [ -f "$pidf" ] && kill "$(cat "$pidf")" 2>/dev/null
        fusermount3 -uz "$d" 2>/dev/null
        # Audit 2026-11-24 #29: allow-other stays (Abyss reads as uid 1000 through the rshared bind), but with
        # default-permissions + umask 0277 the kernel lets only uid 1000 (owner, read) and root in, not every user.
        rclone mount "pi:$dir" "$d" --read-only --allow-other --default-permissions --uid 1000 --gid 1000 --umask 0277 \
          --dir-cache-time 5m --contimeout 5s --timeout 30s --low-level-retries 2 --log-level NOTICE \
          --sftp-shell-type none --sftp-disable-hashcheck >/tmp/rclone.$name.log 2>&1 &
        echo $! > "$pidf"
        i=0; while [ $i -lt 15 ] && ! mounted "$d"; do sleep 1; i=$((i + 1)); done
        if mounted "$d"; then log "Pi $name mounted (read-only)"; else log "Pi $name mount failed: $(tail -c 300 /tmp/rclone.$name.log | tr -d '\n')"; fi
      fi
    elif mounted "$d" && [ "${n:-0}" -ge 2 ]; then
      fusermount3 -uz "$d"; [ -f "$pidf" ] && kill "$(cat "$pidf")" 2>/dev/null
      log "Pi $name offline: unmounted"
    fi
  done
}

# SHAREDRIVE (2026-11-24): the Pi's USB drive, served READ-ONLY by `rclone serve http` on the Pi's Tailscale address,
# port open to this NUC only (D:\scratchpad\nuc\sharedrive\README.md). rclone's http backend has no write support at
# all, and --read-only is on top. No login: the Pi firewall is the gate. Same up/miss/unmount rules as the Pi SFTP.
# OUTCOME 2026-11-24: `rclone lsl --http-url http://100.64.0.11:8790/ :http:` from this sidecar listed the 2
# Novashare files with sizes and dates (the 1.76 page's "#file"/"?download=zip" links are ignored by the backend).
http_cycle() {
  [ -n "$HTTP_SHARES" ] || return 0
  for pair in $HTTP_SHARES; do
    name=${pair%%=*}; url=${pair#*=}; d=$ROOT/http/$name; pidf=/tmp/rclone.http-$name.pid
    hp=${url#*://}; hp=${hp%%/*}; host=${hp%:*}; port=${hp##*:}
    mkdir -p "$d"
    if up "$host" "$port"; then
      hit "http-$name"
      if ! mounted "$d"; then
        [ -f "$pidf" ] && kill "$(cat "$pidf")" 2>/dev/null
        fusermount3 -uz "$d" 2>/dev/null
        rclone mount :http: "$d" --http-url "$url" --read-only --allow-other --default-permissions --uid 1000 \
          --gid 1000 --umask 0277 --dir-cache-time 1m --contimeout 5s --timeout 30s --low-level-retries 2 \
          --log-level NOTICE >/tmp/rclone.http-$name.log 2>&1 &
        echo $! > "$pidf"
        i=0; while [ $i -lt 15 ] && ! mounted "$d"; do sleep 1; i=$((i + 1)); done
        if mounted "$d"; then log "HTTP $name mounted (read-only)"; else log "HTTP $name mount failed: $(tail -c 300 /tmp/rclone.http-$name.log | tr -d '\n')"; fi
      fi
    elif mounted "$d" && [ "$(miss "http-$name")" -ge 2 ]; then
      fusermount3 -uz "$d"; [ -f "$pidf" ] && kill "$(cat "$pidf")" 2>/dev/null
      log "HTTP $name offline: unmounted"
    fi
  done
}

cleanup() {
  log "stopping: unmounting"
  for d in "$ROOT"/pc/* "$ROOT"/pi/* "$ROOT"/nas/* "$ROOT"/http/*; do
    [ -d "$d" ] || continue
    if mounted "$d"; then umount -l "$d" 2>/dev/null || fusermount3 -uz "$d" 2>/dev/null; fi
  done
  for f in /tmp/rclone.*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; done
  exit 0
}
trap cleanup TERM INT

# rclone's SFTP remote "pi", from the environment only (no config file, no secret: key-based).
export RCLONE_CONFIG_PI_TYPE=sftp RCLONE_CONFIG_PI_HOST="$PI_HOST" RCLONE_CONFIG_PI_PORT="$PI_PORT" \
  RCLONE_CONFIG_PI_USER="$PI_USER" RCLONE_CONFIG_PI_KEY_FILE="$PI_KEY" RCLONE_CONFIG_PI_KNOWN_HOSTS_FILE="$PI_KNOWN" \
  RCLONE_CONFIG_PI_SHELL_TYPE=none RCLONE_CONFIG_PI_DISABLE_HASHCHECK=true \
  RCLONE_CONFIG_PI_HOST_KEY_ALGORITHMS="${PI_HOSTKEY_ALGOS:-ssh-ed25519}"
# Host key algorithm pinned to ed25519 (2026-11-24): the known_hosts file holds the Pi's ed25519 key only (copied
# from the NUC's trusted known_hosts); without this Go negotiates ECDSA and fails with "knownhosts: key mismatch".
# Also: rclone 1.69 logs a NOTICE that no config file exists; harmless, the remote comes from the environment.

mkdir -p "$ROOT"
log "started (every ${EVERY}s; PC ${PC_HOST:-off}, Pi ${PI_HOST:-off})"
while :; do
  pc_cycle
  nas_cycle
  pi_cycle
  http_cycle
  touch /tmp/alive
  sleep "$EVERY" &
  wait $!
done
