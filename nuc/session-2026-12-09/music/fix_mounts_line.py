#!/usr/bin/env python3
"""fix_mounts_line.py - repair mounts.sh line from patch_jason_music.py (2026-12-09): its comment swallowed
"; pidf=..." (pidf: parameter not set). Rewrites that one line with the comment at the end."""
BS = chr(92)
p = "/home/user/nuc-homelab/abyss/mounts/mounts.sh"
lines = open(p).read().split("\n")
hit = [i for i, l in enumerate(lines) if "dir=$(printf '%b'" in l]
assert len(hit) == 1, hit
i = hit[0]
indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
lines[i] = (indent + "name=${pair%%=*}; dir=$(printf '%b' \"${pair#*=}\"); d=$ROOT/pi/$name; pidf=/tmp/rclone.$name.pid"
            "   # %b: " + BS + "040 = space in a folder name (12-09)")
open(p, "w").write("\n".join(lines))
print(lines[i])
