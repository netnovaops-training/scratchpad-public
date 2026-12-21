#!/bin/sh
# Stop the vault-dependent containers before a reboot; bring them back after.
#
# UPDATE 2026-12-01 (autopilot, ticket P2-SEC-vault-guard-fails-boot-looks-encrypted):
#   /mnt/vault is no longer LUKS. It is /dev/sda1, plain ext4, mounted by
#   /etc/fstab with nofail (Jason 2026-12-01: encrypt nothing, the vault stays
#   plain). The old mounted() grepped the mount SOURCE for "vault" (the LUKS
#   mapper name); the source is now /dev/sda1, so mounted() was always false:
#     - vault-containers.service ("up") refused at every boot and hit its
#       start limit (failed since 11-20),
#     - vault-shield.service ("shield") STOPPED find on 11-28 19:34 although
#       the vault was mounted.
#   Fix: mounted() now asks `mountpoint -q` (is anything mounted there?).
#   The marker check in "up" (photos/ + immich/ must exist) still guards
#   against the wrong disk. The nofail fstab line means a missing disk still
#   lets Docker start against an empty directory, so the shield stays.
#   SERVICES now lists the containers that really mount /mnt/vault today
#   (docker inspect 2026-12-01): find, kavita, nuc-homelab-abyss-1,
#   nuc-homelab-abyss-mounts-1. The nine old names (immich-*, gphotos-*,
#   gconnect, photo-squeeze) no longer exist.
#   Verified 2026-12-01: see the ticket's History for the test table.
#   The text below, from 2026-09-10, is kept as history; the LUKS / hand-unlock
#   and "nine containers" parts no longer apply.
#
# Jason, 2026-09-10: "i would like to restart nuc and boot the nuc and drive
# to load".
#
# WHY THIS EXISTS, and it is not caution for its own sake. /mnt/vault is a
# LUKS volume on /dev/sda1 that is unlocked BY HAND. There is no entry in
# /etc/fstab and no keyfile, so after a reboot the vault is simply not there
# until somebody types the passphrase.
#
# Docker does not wait, and it does not complain. When a bind-mount source
# is missing it CREATES IT -- an empty directory, owned by root. That was
# observed on this machine today: renaming a documents folder left Docker
# to recreate the old path as an empty root-owned directory the moment a
# container restarted.
#
# Now apply that to nine containers whose data lives on the vault:
#
#   immich-postgres  /mnt/vault/immich/postgres   THE PHOTO DATABASE. Postgres
#                                                 on an empty data directory
#                                                 can initialise a brand new
#                                                 empty cluster.
#   immich-server    /mnt/vault/photos            the library itself
#   gphotos-jason    /mnt/vault/photos/jason      rclone sync targets. An
#   gphotos-robin      /mnt/vault/photos/robin        empty local side is how a
#   gphotos-mom      /mnt/vault/photos/mom        mirror decides everything
#   gphotos-casey      /mnt/vault/photos/casey        was deleted.
#   gconnect         /mnt/vault/photos
#   photo-squeeze    /mnt/vault/photos
#   find             /mnt/vault/drive             the search index's Drive mirror
#
# So: stop them first, unlock, verify, then start. The verification is the
# part that matters -- `df /mnt/vault` on an UNMOUNTED vault cheerfully
# reports the root filesystem, so "it has plenty of space" is not evidence
# that anything is mounted.
#
#   ./vault-guard.sh down     # before rebooting
#   ./vault-guard.sh status   # is the vault really mounted?
#   ./vault-guard.sh up       # after the disk is mounted
set -e

REPO="${REPO:-/home/user/nuc-homelab}"
DEV="${VAULT_DEV:-/dev/sda1}"
MOUNT="${VAULT_MOUNT:-/mnt/vault}"

# Containers that bind-mount something under /mnt/vault (docker inspect, 2026-12-01).
SERVICES="${VAULT_SERVICES:-find kavita nuc-homelab-abyss-1 nuc-homelab-abyss-mounts-1}"

mounted() {
    # NOT df and NOT `test -d`. The directory always exists; what matters is
    # whether a separate filesystem is mounted on it. mountpoint -q answers
    # exactly that, whatever the device is called (LUKS mapper or /dev/sda1).
    mountpoint -q "$MOUNT" 2>/dev/null
}

case "${1:-status}" in

status)
    if mounted; then
        echo "  vault MOUNTED: $(findmnt -n -o SOURCE,SIZE,USED "$MOUNT")"
    else
        echo "  vault NOT MOUNTED."
        echo "  ($MOUNT exists as a plain directory on the root disk --"
        echo "   df would report the root filesystem and look healthy.)"
    fi
    echo "  running containers that need it:"
    for s in $SERVICES; do
        st=$(docker inspect -f '{{.State.Status}}' "$s" 2>/dev/null || echo absent)
        printf '    %-28s %s\n' "$s" "$st"
    done
    ;;

down)
    echo "  stopping the containers that live on the vault, so a reboot"
    echo "  cannot start them against empty directories."
    for s in $SERVICES; do
        docker stop "$s" >/dev/null 2>&1 && echo "    stopped $s" || true
    done
    echo
    echo "  Safe to reboot now. Afterwards (fstab mounts it; if not):"
    echo "    sudo mount $MOUNT"
    echo "    $0 up"
    ;;

up)
    if ! mounted; then
        echo "  REFUSING TO START: the vault is not mounted."
        echo "  Mount it first (fstab entry, $DEV):"
        echo "    sudo mount $MOUNT"
        exit 1
    fi
    # A mounted-but-wrong volume is the other way this goes badly, so check
    # for something that is only ever on the real vault.
    if [ ! -d "$MOUNT/photos" ] || [ ! -d "$MOUNT/immich" ]; then
        echo "  REFUSING TO START: $MOUNT is mounted but does not look like"
        echo "  the vault -- no photos/ or immich/ directory. Check what is"
        echo "  mounted there before going further."
        exit 1
    fi
    echo "  vault verified: $(findmnt -n -o SOURCE,SIZE,USED "$MOUNT")"
    # `docker start`, NOT `docker compose up`. These containers can belong
    # to different compose projects, so a compose command run from one
    # directory answers "no such service" for the others. The containers
    # already exist; they only need starting, and docker start does not care
    # which project created them.
    for s in $SERVICES; do
        if docker start "$s" >/dev/null 2>&1; then
            echo "    started $s"
        else
            state=$(docker inspect -f '{{.State.Status}}' "$s" 2>/dev/null || echo absent)
            echo "    $s: $state"
        fi
    done
    ;;

shield)
    # Run by vault-shield.service right after Docker. If the vault is not
    # there, stop anything Docker has just started against an empty
    # directory -- and say so loudly in the journal, because a silent guard
    # is one nobody notices has stopped working.
    if mounted; then
        echo "  vault is mounted; nothing to shield"
        exit 0
    fi
    echo "  VAULT NOT MOUNTED -- stopping containers Docker may have started"
    echo "  against empty directories. Mount it and they come back by"
    echo "  themselves (vault-containers.path is watching)."
    stopped=0
    for s in $SERVICES; do
        if [ "$(docker inspect -f '{{.State.Status}}' "$s" 2>/dev/null)" = "running" ]; then
            docker stop "$s" >/dev/null 2>&1 && echo "    stopped $s"
            stopped=$((stopped + 1))
        fi
    done
    [ "$stopped" -eq 0 ] && echo "    none were running -- good"
    exit 0
    ;;

*)
    echo "usage: $0 {down|up|status|shield}"
    exit 2
    ;;
esac
