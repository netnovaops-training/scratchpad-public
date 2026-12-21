#!/usr/bin/env bash
# collect_remote.sh - NUC side of `work sync` for devices with no Gitea login (Pi 5, Pat). 2026-12-21.
# 1. runs `work save all` on the device (snapshots go to local bares ~/.wip/<repo>.git there),
# 2. fetches those refs into ~/.cache/work/<device>/<repo>.git here and pushes refs/wip/* to Gitea,
#    refs/promote/<branch> (tested + committed on the device) become normal Gitea branches,
# 3. uploads each folder in the device's ~/projects to Google Drive (encrypted) over sftp.
set -uo pipefail
W=$HOME/bin/work
for spec in "pi5 100.64.0.11" "pat 100.64.0.16"; do
  dev=${spec%% *}; host=${spec#* }; S="ssh -p 850 -o BatchMode=yes -o ConnectTimeout=15 jason@$host"
  $S '~/bin/work save all' > /dev/null 2>&1 || echo "[$dev] save on device failed"
  for b in $($S 'ls -d ~/.wip/*.git 2>/dev/null'); do
    repo=$(basename "$b" .git); c=$HOME/.cache/work/$dev/$repo.git
    [ -d "$c" ] || git init -q --bare "$c"
    git -C "$c" fetch -q "ssh://jason@$host:850$b" '+refs/wip/*:refs/wip/*' '+refs/promote/*:refs/promote/*' 2>/dev/null || { echo "[$dev] fetch $repo failed"; continue; }
    u=http://127.0.0.1:3000/Jason/$repo.git
    # jasons-site never goes to Gitea (scrubbed history there): the Pi copy belongs in the NUC bare repo
    [ "$repo" = jasons-site ] && u=/home/user/repos/jasons-site.git
    git -C "$c" push -q --force "$u" 'refs/wip/*:refs/wip/*' 2>&1 | tail -1
    for p in $(git -C "$c" for-each-ref --format='%(refname)' refs/promote); do
      git -C "$c" push -q "$u" "$p:refs/heads/${p#refs/promote/}" 2>&1 | tail -1 && git -C "$c" update-ref -d "$p" && echo "[$dev] promoted $repo ${p#refs/promote/}"
    done
    echo "[$dev] saved $repo to Gitea"
  done
  for e in $($S 'cd ~/projects 2>/dev/null && for d in */; do echo "${d%/}=$(readlink -f "$d")"; done'); do
    "$W" upload-remote "$dev" "$host" "${e%%=*}" "${e#*=}"
  done
done
