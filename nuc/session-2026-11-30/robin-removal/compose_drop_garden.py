#!/usr/bin/env python3
"""compose_drop_garden.py - 2026-12-02: take the garden catalogue services and Robin's entries out of the NUC compose.

Jason 2026-12-02: remove the garden catalogue, its backups and Robin's information. Removes services garden-db,
weather-collector, garden-orchestrator(-auth), garden (retired), volume garden_db_data, network
garden_default, the OIDC client "garden", and Robin's two folders from INDEX_OWNERS. Keeps "vector" (the
general log shipper; only its container name says garden). Backup first; each piece must match once.
OUTCOME: see the session README, "Robin removal".
"""
import shutil
import sys

F = "/home/user/nuc-homelab/docker-compose.yml"
shutil.copy2(F, "/home/user/archive/2026-12-02/docker-compose.yml.before-garden-removal")
s = open(F, encoding="utf-8").read()


def cut(old, new=""):
    global s
    if s.count(old) != 1:
        sys.exit(f"refused: {s.count(old)} x {old[:70]!r}")
    s = s.replace(old, new)


def cut_between(start, end):
    global s
    if s.count(start) != 1:
        sys.exit(f"refused start {start!r}")
    i = s.index(start)
    j = s.index(end, i)
    s = s[:i] + s[j:]


cut_between("  garden-db:\n", "  vector:\n")
cut_between("  weather-collector:\n", "  crowdsec:\n")
cut("  garden_db_data:\n")
cut("  # The GitHub garden-for-all project's network (~/garden-for-all).\n  garden_default:\n    external: true\n")
cut('        {"id":"garden","public":true,"redirect_uris":["garden:/oauth2redirect"]},\n')
cut(",/data/documents/robin:guest-robin-3-f874df27@invite.local|user1@example.com"
    ",/data/documents/shared/garden:guest-robin-3-f874df27@invite.local|user1@example.com")
open(F, "w", encoding="utf-8").write(s)
print("written")
