#!/usr/bin/env python3
"""stage_abyss_music.py - stage ONLY the Abyss music lines of docker-compose.yml (2026-12-09).
The working file holds other people's uncommitted edits; this builds HEAD + the 3 music lines and puts that blob
in the index (git update-index --cacheinfo), so the working file is untouched."""
import subprocess

R = "/home/user/nuc-homelab"
g = lambda *a, **k: subprocess.run(["git", "-C", R, *a], check=True, capture_output=True, **k).stdout
head = g("show", "HEAD:docker-compose.yml").decode()
work = open(R + "/docker-compose.yml").read().split("\n")
pick = lambda key: [l for l in work if key in l]
out = []
for line in head.split("\n"):
    if line.startswith("      - ABYSS_FIND="):
        line = pick("      - ABYSS_FIND=")[0]
    elif line.startswith("      - PI_DIRS="):
        line = pick("      - PI_DIRS=")[0]
    elif line == "    pids_limit: 64" and "abyss-mounts" in "\n".join(out[-40:]):
        line = pick("pids_limit: 128")[0]
    out.append(line)
new = "\n".join(out)
assert new.count("pi-jason-music=") == 1 and new.count("pids_limit: 128") == 1, "check"
sha = g("hash-object", "-w", "--stdin", input=new.encode()).decode().strip()
mode = g("ls-files", "-s", "docker-compose.yml").decode().split()[0]
g("update-index", "--cacheinfo", f"{mode},{sha},docker-compose.yml")
g("add", "abyss/mounts/mounts.sh")
print(g("diff", "--cached", "--stat").decode())
