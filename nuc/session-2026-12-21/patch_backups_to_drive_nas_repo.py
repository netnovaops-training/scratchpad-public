#!/usr/bin/env python3
"""Switch backups-to-drive.sh copy 1 from the SSD Kopia repo to the NAS Kopia repo. 2026-12-21.

WHY: the SSD job (02:15) was turned off today (Jason: "Maybe the kopia doesnt need to sync to that maybe.
The Nas instead"); its repo /mnt/vault/backups/kopia-nuc-repo is root-owned, so copy 1 failed every night
since 12-13, and Jason is deleting it. The NAS repo (docker volume nas_computer_backup, CIFS uid=1000) is
only reachable inside a container, so rclone runs in caddy:latest (same image kopia-nuc.sh uses), as user
1000, with the host rclone binary and the host rclone config (read-write: rclone refreshes its Drive token).
Run on the NUC: python3 patch_backups_to_drive_nas_repo.py ~/bin/backups-to-drive.sh
"""
import sys

p = sys.argv[1]
s = open(p).read()

old_call = ('sync_one "kopia repo" "$V/kopia-nuc-repo" gdrive:Backups/kopia-nuc-repo '
            '"gdrive:Backups/kopia-nuc-repo-old/$D"\n')
new_call = '''# copy 1 (2026-12-21): the NAS Kopia repo, read inside a container (the CIFS volume is not mounted on the host).
#   WAS: $V/kopia-nuc-repo on the USB SSD (root-owned blobs, failed nightly 12-13..12-20; SSD Kopia job off 12-21).
nas_repo_sync() {
  docker run --rm --user 1000:1000 -e HOME=/tmp \\
    -v nas_computer_backup:/repo:ro -v "$HOME/bin/rclone":/rclone:ro -v "$HOME/.config/rclone":/rcfg \\
    --entrypoint /rclone caddy:latest --config /rcfg/rclone.conf \\
    sync /repo gdrive:Backups/kopia-nas-repo --backup-dir "gdrive:Backups/kopia-nas-repo-old/$D" "${OPT[@]}"
}
rc=0; nas_repo_sync || rc=$?
if [ "$rc" -eq 0 ]; then echo "kopia NAS repo done $(date -Is)"; else echo "kopia NAS repo FAILED rc=$rc $(date -Is)"; fail=1; fi
'''
assert s.count(old_call) == 1, "copy 1 line not found (already patched?)"
s = s.replace(old_call, new_call)

old_doc = "#   1 Kopia repo on the USB vault (NUC home incl. ~/pi-backup; Kopia already encrypts it) -> gdrive:Backups/kopia-nuc-repo\n"
new_doc = ("#   1 Kopia repo on the NAS (NUC home incl. ~/pi-backup + docker dumps; Kopia already encrypts it)\n"
           "#     -> gdrive:Backups/kopia-nas-repo (was the USB-SSD repo -> kopia-nuc-repo until 2026-12-21)\n")
assert s.count(old_doc) == 1
s = s.replace(old_doc, new_doc)

with open(p, 'r+', newline='\n') as f:   # in place: keep the inode
    f.write(s)
    f.truncate()
print("patched", p)
