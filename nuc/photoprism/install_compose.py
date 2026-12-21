#!/usr/bin/env python3
"""install_compose.py - add the PhotoPrism services and the nas_pictures volume to ~/nuc-homelab/docker-compose.yml.

Inserts compose-services.yml just before the top-level `volumes:` line and compose-volume.yml just after it.
Writes in place (same inode) and refuses to run twice. Backup made first in ~/archive/2026-11-24/photoprism/.
"""
import pathlib, sys

H = pathlib.Path.home()
DC = H / "nuc-homelab" / "docker-compose.yml"
SRC = pathlib.Path(sys.argv[1])  # folder holding compose-services.yml and compose-volume.yml
text = DC.read_text()
if "\n  photoprism:\n" in text:
    sys.exit("photoprism already in compose; nothing changed")
svc = (SRC / "compose-services.yml").read_text().rstrip("\n") + "\n\n"
vol = (SRC / "compose-volume.yml").read_text().rstrip("\n") + "\n"
lines = text.splitlines(keepends=True)
idx = [i for i, l in enumerate(lines) if l == "volumes:\n"]
if len(idx) != 1:
    sys.exit(f"expected one top-level volumes: line, found {len(idx)}")
i = idx[0]
lines[i:i + 1] = [svc, "volumes:\n", vol]
with open(DC, "r+") as f:  # keep the inode
    f.seek(0); f.write("".join(lines)); f.truncate()
print("compose: photoprism, photoprism-db and nas_pictures added")
