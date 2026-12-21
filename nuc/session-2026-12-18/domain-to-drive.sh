#!/usr/bin/env bash
# NUC ~/bin/domain-to-drive.sh (Jason 12-18, 9 PM job): the whole project domain's assets -> Google Drive
# gdrive:"Project Domain"/<part>. In: AI art, screensaver / Living Scenes, /home wall assets (garden pictures,
# ivy-beta), the Living Scenes worktree, session scratchpad scripts (staged by the PC into ~/export-staging/scratch).
# Out (Jason): Music and his personal photos (/mnt/vault/media/photos) are never sources; also .git, *.before*
# backups, wall junk/. Files removed at the source move to "Project Domain/old/<date>/<part>", never deleted.
# Usage: domain-to-drive.sh [--dry-run]
set -euo pipefail
exec 9>"$HOME/.cache/domain-to-drive.lock"; flock -n 9 || { echo "already running, skip $(date -Is)"; exit 0; }
DRY="${1:-}"; T="gdrive:Project Domain"; D=$(date +%F)
F=(--exclude ".git/**" --exclude "*.before*" --exclude "**/*.before*/**" --exclude "junk/**" --exclude "app-before-*/**")
part() { local src="$1" name="$2"; [ -d "$src" ] || { echo "skip missing $src"; return; }
  case "$src" in *[Mm]usic*|/mnt/vault/media/photos*) echo "REFUSED excluded source $src"; return;; esac
  ~/bin/rclone sync "$src" "$T/$name" --backup-dir "$T/old/$D/$name" "${F[@]}" $DRY \
    --transfers 8 --checkers 16 --drive-chunk-size 64M --stats 0 --log-level NOTICE
  echo "$name ok"; }
part /mnt/vault/media/ai-art ai-art
part /mnt/vault/media/screensaver screensaver
part "$HOME/nuc-homelab/web/public/wall" home-wall
part "$HOME/afk-wt-1218" living-scenes-worktree
part "$HOME/export-staging/scratch" scratchpad-scripts
[ -z "$DRY" ] && echo "done $(date -Is): $(~/bin/rclone size "$T" --exclude "old/**" --json)"
