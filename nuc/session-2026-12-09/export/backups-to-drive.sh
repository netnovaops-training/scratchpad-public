#!/usr/bin/env bash
# Copy the latest backups (not media) to Google Drive. NUC: ~/bin/backups-to-drive.sh, nightly after kopia-vault.
# Ticket P1-BAK-export-whole-project-base-media-private (Jason 2026-12-13: "the latest backups need to go to drive
# of my work like codes ... everything that would be difficult to recreate").
#   1 Kopia repo on the USB vault (NUC home incl. ~/pi-backup; Kopia already encrypts it) -> gdrive:Backups/kopia-nuc-repo
#   2 pc-databases + household (not encrypted on disk) -> rclone crypt gdcrypt:vault/<name>
#   3 env/secret files staged in ~/export-staging/env-files (by env_to_drive_stage) -> gdcrypt:env-files
# `sync --backup-dir`: anything removed at the source moves to a dated old/ folder on Drive, never deleted outright.
# Not included on purpose: /mnt/vault/backups/docker (203 GB, mostly media volumes) -> separate ticket.
set -euo pipefail
# one run at a time (2026-12-13: the 04:20 cron started a 2nd Kopia sync next to a manual run)
exec 9>"$HOME/.cache/backups-to-drive.lock"; flock -n 9 || { echo "already running, skip $(date -Is)"; exit 0; }
V=/mnt/vault/backups
D=$(date +%F)
R=~/bin/rclone
PW="$(~/bin/pass item view --vault-name "NUC services" --item-title "rclone crypt project-base (Google Drive export)" --field password | tr -d '\r\n')"
[ "${#PW}" -ge 32 ] || { echo "passphrase not readable (length ${#PW})"; exit 1; }
export RCLONE_CONFIG_GDCRYPT_TYPE=crypt RCLONE_CONFIG_GDCRYPT_REMOTE="gdrive:Backups/project-base-encrypted"
export RCLONE_CONFIG_GDCRYPT_FILENAME_ENCRYPTION=standard RCLONE_CONFIG_GDCRYPT_DIRECTORY_NAME_ENCRYPTION=true
RCLONE_CONFIG_GDCRYPT_PASSWORD="$(printf %s "$PW" | $R obscure -)"; export RCLONE_CONFIG_GDCRYPT_PASSWORD; unset PW
OPT=(--transfers 8 --checkers 16 --drive-chunk-size 64M --stats 0 --log-level NOTICE)

$R sync "$V/kopia-nuc-repo" gdrive:Backups/kopia-nuc-repo --backup-dir "gdrive:Backups/kopia-nuc-repo-old/$D" "${OPT[@]}"
echo "kopia repo done $(date -Is)"
for n in pc-databases household; do
  $R sync "$V/$n" "gdcrypt:vault/$n" --backup-dir "gdcrypt:old/$D/vault/$n" "${OPT[@]}"
  echo "$n done $(date -Is)"
done
if [ -d ~/export-staging/env-files ]; then
  $R sync ~/export-staging/env-files gdcrypt:env-files --backup-dir "gdcrypt:old/$D/env-files" "${OPT[@]}"
  echo "env-files done $(date -Is)"
fi
