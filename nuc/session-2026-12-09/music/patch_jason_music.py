#!/usr/bin/env python3
"""patch_jason_music.py - Abyss Find also lists the original "Jason's Music" folder (2026-12-09).

Jason 12-09: "I want the original folders the 5k songs or so" = NAS Music/Jason's Music (4,746 songs), next to the
deduped Library. PI_DIRS is a space-separated list, so mounts.sh now decodes octal escapes in the folder path
(printf %b): "\\040" = space. Adds jmusic=/mnt/music/Jason's\\040Music to PI_DIRS and
pi-jason-music=/find/remote/pi/jmusic! to ABYSS_FIND. Both read-only (rclone --read-only, Pi key sftp-server -R).
Idempotent; backups in ~/archive/2026-12-09/.
"""
import shutil
import time

BS = chr(92)
H = "/home/user/nuc-homelab/"
stamp = time.strftime("%H%M%S")

m = H + "abyss/mounts/mounts.sh"
s = open(m).read()
old = "name=${pair%%=*}; dir=${pair#*=}; d=$ROOT/pi/$name"
new = "name=${pair%%=*}; dir=$(printf '%b' \"${pair#*=}\"); d=$ROOT/pi/$name   # %b: " + BS + "040 = space (12-09)"
if old in s:
    shutil.copy2(m, f"/home/user/archive/2026-12-09/mounts.sh.bak-jmusic-{stamp}")
    open(m, "w").write(s.replace(old, new))
    print("mounts.sh patched")

c = H + "docker-compose.yml"
s = open(c).read()
if "pi-jason-music=" not in s:
    o1 = "music=/mnt/music/Library   #"
    n1 = "music=/mnt/music/Library jmusic=/mnt/music/Jason's" + BS + "040Music   #"
    o2 = ",pi-music=/find/remote/pi/music!"
    n2 = o2 + ",pi-jason-music=/find/remote/pi/jmusic!"
    assert s.count(o1) == 1 and s.count(o2) == 1
    shutil.copy2(c, f"/home/user/archive/2026-12-09/docker-compose.yml.bak-jmusic-{stamp}")
    open(c, "w").write(s.replace(o1, n1).replace(o2, n2))
    print("compose patched")
