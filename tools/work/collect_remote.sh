#!/usr/bin/env bash
# collect_remote.sh - NUC side of `work sync` for devices with no Gitea login (Pi 5, Pat). 2026-12-21.
# 1. runs `work save all` on the device (snapshots go to local bares ~/.wip/<repo>.git there),
# 2. fetches those refs into ~/.cache/work/<device>/<repo>.git here and pushes refs/wip/* to Gitea,
#    refs/promote/<branch> (tested + committed on the device) become normal Gitea branches,
# 3. uploads each folder in the device's ~/projects to Google Drive (encrypted) over sftp,
# 4. (2026-12-21, P1-BAK step 3) uploads the device's crontab and each "name /abs/path" line of its
#    ~/.config/work/extra as wcrypt:<device>/folders/<name> (live code outside ~/projects).
# Exit code (2026-12-22): 1 if any save, fetch, push or upload failed, so `work sync` ends with rc 1. A device that does not answer
# ssh is logged as OFFLINE in work.log and is NOT a failure: Pat is often off, and an alert every 4 h would be noise.
# Test: tools/work/test_collect_remote.sh (stub ssh + work, no network).
set -uo pipefail
W=${WORK_BIN:-$HOME/bin/work}
LOG=${WORK_STATE:-$HOME/.local/state/work}/work.log
fail=0
# note TEXT: one line to stdout (work-sync.log) and to work.log, where the sync result is read
note() { printf '%s\n' "$*"; printf '[%s] %s\n' "$(date '+%F %T')" "$*" >> "$LOG"; }
for spec in "pi5 100.64.0.11" "pat 100.64.0.16"; do
  dev=${spec%% *}; host=${spec#* }; S="ssh -p 850 -o BatchMode=yes -o ConnectTimeout=15 jason@$host"
  $S true > /dev/null 2>&1 || { note "OFFLINE $dev: no ssh answer, nothing copied this run"; continue; }
  $S '~/bin/work save all' > /dev/null 2>&1 || { note "[$dev] save on device failed"; fail=1; }
  for b in $($S 'ls -d ~/.wip/*.git 2>/dev/null'); do
    repo=$(basename "$b" .git); c=$HOME/.cache/work/$dev/$repo.git
    [ -d "$c" ] || git init -q --bare "$c"
    git -C "$c" fetch -q "ssh://jason@$host:850$b" '+refs/wip/*:refs/wip/*' '+refs/promote/*:refs/promote/*' 2>/dev/null || { note "[$dev] fetch $repo failed"; fail=1; continue; }
    u=http://127.0.0.1:3000/Jason/$repo.git
    # jasons-site never goes to Gitea (scrubbed history there): the Pi copy belongs in the NUC bare repo
    [ "$repo" = jasons-site ] && u=/home/user/repos/jasons-site.git
    git -C "$c" push -q --force "$u" 'refs/wip/*:refs/wip/*' 2>&1 | tail -1 || { note "[$dev] push $repo failed"; fail=1; continue; }
    for p in $(git -C "$c" for-each-ref --format='%(refname)' refs/promote); do
      git -C "$c" push -q "$u" "$p:refs/heads/${p#refs/promote/}" 2>&1 | tail -1 && git -C "$c" update-ref -d "$p" && echo "[$dev] promoted $repo ${p#refs/promote/}"
    done
    echo "[$dev] saved $repo to Gitea"
  done
  for e in $($S 'cd ~/projects 2>/dev/null && for d in */; do [ -d "$d" ] && echo "${d%/}=$(readlink -f "$d")"; done'); do
    "$W" upload-remote "$dev" "$host" "${e%%=*}" "${e#*=}" || fail=1
  done
  if $S 'mkdir -p ~/.local/state/work/export && crontab -l > ~/.local/state/work/export/crontab.txt 2>/dev/null'; then
    "$W" upload-remote "$dev" "$host" device-export "/home/user/.local/state/work/export" folders || fail=1
  fi
  for e in $($S 'f=$HOME/.config/work/extra; [ -f "$f" ] && grep -v "^#" "$f" | while read -r n p r; do [ -n "$p" ] && echo "$n=$p"; done'); do
    "$W" upload-remote "$dev" "$host" "${e%%=*}" "${e#*=}" folders || fail=1
  done
done
exit "$fail"
