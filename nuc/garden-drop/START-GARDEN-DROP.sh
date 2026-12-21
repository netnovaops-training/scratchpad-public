#!/usr/bin/env bash
# START-GARDEN-DROP.sh - start Robin's Garden Drop (staged 2026-11-22). Run it as part of T0943, AFTER the hostname
# Robin opens is chosen and the Caddy site (caddy-garden-drop.snippet) is added with GARDEN_DROP_KEY.
#   bash ~/nuc-homelab/garden-drop/START-GARDEN-DROP.sh
# Tested 2026-11-22 as a sandbox container with the same settings: healthz ok + clamav ok, brand Garden Drop /
# garden, people = robin only, every library off, OCR eng+kor; a clean note from Robin -> 200 into his unsorted; EICAR
# -> 422 and held. Starting it opens no port to the network (127.0.0.1:8101 only).
# Undo (printed at the end): stop the project; the config and data folders stay.
# Variables: F (compose file), CFG (Robin's config folder).
set -euo pipefail
F=~/nuc-homelab/garden-drop/compose.garden-drop.yml; CFG=~/.config/garden-drop
[ -f "$CFG/drop.toml" ] && [ -f "$CFG/garden-drop.env" ] || { echo "run make_garden_config.py first"; exit 1; }
mkdir -p ~/garden-drop-data/unsorted; chmod 700 ~/garden-drop-data
docker compose -f "$F" -p garden-drop up -d --build
s=""
for i in $(seq 1 30); do
  s=$(docker inspect -f '{{.State.Health.Status}}' garden-drop 2>/dev/null || true)
  [ "$s" = healthy ] && break; sleep 2
done
echo "health: $s"
docker exec garden-drop python -c "import share, dropconfig as d, portal; print('brand', share.MANIFEST['name'], d.BRAND['theme'], '| people', sorted(set(portal.WHO.values())), '| error', repr(d.ERROR))"
echo "UNDO: docker compose -f $F -p garden-drop down"
