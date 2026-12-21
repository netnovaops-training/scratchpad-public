#!/usr/bin/env python3
"""patch_compose_pi_music.py - Abyss Find reads NAS Music through the Pi (2026-12-09).

Ticket P2-API-share-music-without-sso-through-novashare, step 2 (Jason chose the Pi route). The Pi has a permanent
read-only NFS mount /mnt/music (fstab, automount). abyss-mounts already reads Pi folders over the forced read-only
SFTP key (PI_DIRS); this adds music=/mnt/music there and pi-music=/find/remote/pi/music! to ABYSS_FIND. Idempotent.
"""
import shutil
import sys
import time

P = "/home/user/nuc-homelab/docker-compose.yml"
s = open(P).read()
if "pi-music=" in s:
    print("already patched")
    sys.exit(0)
for old, new in [("      - PI_DIRS=downloads=/mnt/downloads\n", "      - PI_DIRS=downloads=/mnt/downloads music=/mnt/music\n"),
                 (",share-drive=/find/remote/http/sharedrive!", ",share-drive=/find/remote/http/sharedrive!,pi-music=/find/remote/pi/music!")]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
shutil.copy2(P, f"/home/user/archive/2026-12-09/docker-compose.yml.bak-pimusic-{time.strftime('%H%M%S')}")
open(P, "w").write(s)
print("patched")
