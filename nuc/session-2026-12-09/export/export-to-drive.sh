#!/usr/bin/env bash
# Upload the project-base export to Google Drive, ENCRYPTED (rclone crypt). NUC: ~/bin/export-to-drive.sh
# Ticket P1-BAK-export-whole-project-base-media-private (Jason 2026-12-13: "export and update GitHub and gdrive
# with my entire project base without the media files"; chose nightly encrypted upload).
#
# Source: ~/export-staging/project-base (sent from the PC by export_project_base.sh --docs + export_secret_gate.py).
# Target: gdrive:Backups/project-base-encrypted (file names AND contents encrypted; Drive shows gibberish).
# The crypt remote lives only in environment variables for this run; the passphrase is read from Proton Pass
# ("NUC services" / "rclone crypt project-base (Google Drive export)") and never written to disk or a log.
# `sync` with --backup-dir: files gone from the export move to a dated folder instead of being deleted.
# Restore: same env (see below) then: ~/bin/rclone copy gdcrypt: /some/empty/dir
set -euo pipefail
# one run at a time (2026-12-13: the 04:20 cron started a 2nd Kopia sync next to a manual run)
exec 9>"$HOME/.cache/export-to-drive.lock"; flock -n 9 || { echo "already running, skip $(date -Is)"; exit 0; }
SRC="${1:-$HOME/export-staging/project-base}"
[ -d "$SRC" ] || { echo "no $SRC"; exit 1; }
PW="$(~/bin/pass item view --vault-name "NUC services" --item-title "rclone crypt project-base (Google Drive export)" --field password | tr -d '\r\n')"
[ "${#PW}" -ge 32 ] || { echo "passphrase not readable (length ${#PW})"; exit 1; }
export RCLONE_CONFIG_GDCRYPT_TYPE=crypt
export RCLONE_CONFIG_GDCRYPT_REMOTE="gdrive:Backups/project-base-encrypted"
export RCLONE_CONFIG_GDCRYPT_FILENAME_ENCRYPTION=standard
export RCLONE_CONFIG_GDCRYPT_DIRECTORY_NAME_ENCRYPTION=true
RCLONE_CONFIG_GDCRYPT_PASSWORD="$(printf %s "$PW" | ~/bin/rclone obscure -)"
export RCLONE_CONFIG_GDCRYPT_PASSWORD
unset PW
~/bin/rclone sync "$SRC" gdcrypt:current --backup-dir "gdcrypt:old/$(date +%F)" \
  --transfers 8 --checkers 16 --drive-chunk-size 64M --stats 0 --log-level NOTICE
echo "done $(date -Is): $(~/bin/rclone size gdcrypt:current --json)"
