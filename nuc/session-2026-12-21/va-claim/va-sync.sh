#!/bin/bash
# va-sync.sh (2026-12-21, Jason's design): copy (never sync/delete) the VA claim Drive folders and the two repos to
# /srv/va-claim (chmod 700, not shared), then file new ones into Print Dammit (Jason's folder) via va_to_paperless.py.
# Drive is READ-ONLY (rclone remote va-drive:, scope drive.readonly); repos use read-only deploy keys.
# Run by va-sync.timer every 15 min. Log: journalctl -u va-sync (counts and names only).
set -u
umask 077
D=/srv/va-claim/drive
declare -A F=(
  [dav-handoff]=1AbTm7TOhY0EN3YLxhV0qkZs3i-Yn0-87
  [folder-4]=1t-VkSX9naTXPbQYt5GunzlftTGL6nSa6
  [jason-working]=1wxD6-vvM8HF6QY8xujkUmeCbXWTb0Z2v
  [clinician-packet]=1FEUecPBfJMrlFUknn7Wz6zknRLFbLtds
  [clinician-packet-new]=1XcJvlbdTU-XiSXqXsNBDxaaQBebPWND4
)
if rclone listremotes 2>/dev/null | grep -q '^va-drive:$'; then
  for name in "${!F[@]}"; do
    rclone copy "va-drive:" "$D/$name" --drive-root-folder-id "${F[$name]}" --drive-export-formats docx,pdf \
      --transfers 2 --checkers 4 --bwlimit 4M --stats-one-line -q || echo "drive copy failed: $name"
  done
  for doc in 1zmXGGH6-l6EOp5sWjwxMd_pCCVSpQGSEOEUrgxZjLh4:HANDOFF 14ndZjrYgfoRDRXRQHGMC29zAtCUAhch7TyAwA6LSjlA:DAV-Checklist; do
    rclone backend copyid "va-drive:" "${doc%%:*}" "$D/docs/${doc##*:}.pdf" --drive-export-formats pdf -q 2>/dev/null \
      || echo "doc copy failed: ${doc##*:}"
  done
else
  echo "va-drive: not set up yet (needs Jason's one Google OK); git only this run"
fi
for r in va-claim-work va-claim-checklist; do
  git -C "/srv/va-claim/git/$r" pull -q --ff-only || echo "git pull failed: $r"
done
/usr/bin/python3 /home/user/print-dammit/va_to_paperless.py
