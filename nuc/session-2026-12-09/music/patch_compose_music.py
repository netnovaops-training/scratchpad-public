#!/usr/bin/env python3
"""patch_compose_music.py - add the NUC's read-only NAS Music mount to Abyss Find (2026-12-09).

Ticket P2-API-share-music-without-sso-through-novashare, step 2. The NUC has a permanent read-only NFS mount
/mnt/music (fstab, x-systemd.automount, ro). This binds it read-only into the abyss container at /find/nas/music
(rslave so the automount/NFS mount propagates) and adds source nas-music=/find/nas/music! to ABYSS_FIND ("!" = only
"online" while really mounted, so a NAS outage shows offline, not "no files"). Idempotent. Run on the NUC.
"""
import shutil
import sys
import time

P = "/home/user/nuc-homelab/docker-compose.yml"
s = open(P).read()
if "nas-music=" in s:
    print("already patched")
    sys.exit(0)

anchor = "      - abyss_find_index:/index"
bind = ("      - type: bind                                      # 2026-12-09 NAS Music, NUC fstab NFS ro automount\n"
        "        source: /mnt/music\n"
        "        target: /find/nas/music\n"
        "        read_only: true\n"
        "        bind: {propagation: rslave}\n")
assert s.count(anchor) == 1, "anchor"
s = s.replace(anchor, bind + anchor)

old = ",share-drive=/find/remote/http/sharedrive!"
assert s.count(old) == 1, "find line"
s = s.replace(old, old + ",nas-music=/find/nas/music!")

shutil.copy2(P, f"/home/user/archive/2026-12-09/docker-compose.yml.bak-music-{time.strftime('%H%M%S')}")
open(P, "w").write(s)
print("patched")
