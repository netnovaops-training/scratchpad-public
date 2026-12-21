#!/bin/sh
# apply_home_labels.sh - apply the draft home.* labels (docker-compose.labels.yml) to the
# nuc-homelab compose project, safely, at a quiet time.
#
# Ticket: P2-OPS-give-container-home-labels-list-services (plan step 3, "apply at a quiet time").
# Usage:  bin/apply_home_labels.sh          dry run: checks only, changes nothing
#         bin/apply_home_labels.sh --apply  recreate the containers with the labels (after 22:00)
#         bin/apply_home_labels.sh --undo   recreate them without the labels file (rollback)
#
# Why the checks (found 2026-12-18 14:20 by the autopilot, before any apply):
# - Drift check: an apply runs `up -d`, which would also roll out any compose edit that was
#   never applied. On 12-18 the base config hash matched the running container for all 48
#   active services (0 drift), so labels were the only change. The script re-checks this and
#   refuses to apply if anything else would change.
# - Profiles: 5 live services sit behind compose profiles (cloudflared = "tunnel",
#   gluetun-tor/tor-proxy/download-scan = "downloads", tor-browser = "tor-desktop"). A plain
#   `dc up -d` skips them, so they would stay unlabelled. The script passes the profile of
#   every service that is running now, and only those (no retired profile gets started).
# - Masking: `~/bin/dc config` output goes through `pass run`, which replaced one line with a
#   "concealed by Proton" marker on 12-18; hashes are written to files inside pass run instead.
# - cloudflared is the public way in: its recreate cuts the site for a few seconds.
#
# Never prints secrets: only service names, hashes and health states.
set -eu
cd /home/user/nuc-homelab
MODE=${1:-dry}
TMP=$(mktemp -d)
PROFILES="tunnel downloads tor-desktop"   # profiles with live services on 12-18; re-derived below

# Profiles to pass: those of currently running services (from the compose files), never "retired".
PARGS=""
for p in $PROFILES; do
  for s in $(grep -B30 "profiles: \[\"$p\"\]" docker-compose.yml | grep -o '^  [a-z0-9_-]*:' | tr -d ' :'); do
    if docker ps --filter "label=com.docker.compose.project=nuc-homelab" \
         --filter "label=com.docker.compose.service=$s" --format x | grep -q x; then
      PARGS="$PARGS --profile $p"; break
    fi
  done
done
echo "profiles passed:${PARGS:- none}"

# Network-mode override (added 2026-12-18 16:20, autopilot). Compose stores a container's
# config-hash AFTER it turns network_mode "service:gluetun-tor" into "container:<gluetun id>",
# but `config --hash` hashes the unresolved "service:" text, so every service sharing another's
# network looked drifted. PROVEN 12-18 16:15: with network_mode set to container:01d001892c23...
# the hashes matched the live ones exactly (tor-proxy d22ccd36..., tor-browser ee567a0a...);
# without it they did not (0f749b60..., f96e31fa...). So the 14:30 "drift" was a false alarm,
# not the 16.0.1 -> latest tag edit. This writes the same resolution into a temp override,
# used ONLY for hashing; the real up -d below never sees it.
NETOVR=$TMP/netmode.yml
echo "services:" > $NETOVR
grep -B40 'network_mode: "service:' docker-compose.yml | awk '
  /^  [a-z0-9_-]+:/ {svc=$1; sub(":","",svc)}
  /network_mode: "service:/ {t=$0; sub(/.*service:/,"",t); sub(/".*/,"",t); print svc, t}' | sort -u |
while read svc target; do
  id=$(docker ps -q --no-trunc --filter label=com.docker.compose.project=nuc-homelab \
         --filter "label=com.docker.compose.service=$target" | head -1)
  [ -n "$id" ] && printf '  %s:\n    network_mode: "container:%s"\n' "$svc" "$id" >> $NETOVR
done
[ "$(wc -l < $NETOVR)" -gt 1 ] && NETF="-f $NETOVR" || NETF=""

/home/user/bin/pass run --env-file .env -- sh -c "
  docker compose -f docker-compose.yml $NETF $PARGS config --hash '*' > $TMP/base 2>/dev/null
  docker compose -f docker-compose.yml -f docker-compose.labels.yml $NETF $PARGS config --hash '*' > $TMP/lab 2>/dev/null"
docker ps -a --filter label=com.docker.compose.project=nuc-homelab \
  --format '{{.Label "com.docker.compose.service"}} {{.Label "com.docker.compose.config-hash"}}' | sort -u > $TMP/live
sort $TMP/base > $TMP/b; sort $TMP/lab > $TMP/l

# Look-alike guard (added 2026-12-18 22:15, autopilot). Images that compose builds carry the
# com.docker.compose.project/service labels, so a container started from one by plain
# `docker run` (a test sandbox) looks like a second replica of that service to compose.
# FOUND 12-18 22:10: nsq-sandbox (docker run of nuc-homelab-intake, another session's
# Novashare test) had project=nuc-homelab service=intake and no config-hash; the join above
# picked its empty hash, so intake showed as "drift", and `up -d` could have removed or
# recreated that sandbox in the middle of the test. Live entries are now taken only from
# containers that compose created (they have a config-hash), and --apply refuses while any
# look-alike exists.
LOOKALIKE=$(docker ps -a --filter label=com.docker.compose.project=nuc-homelab \
  --format '{{.Names}} {{.Label "com.docker.compose.config-hash"}}' | awk 'NF==1{print $1}' | tr '\n' ' ')
awk 'NF==2' $TMP/live > $TMP/live2 && mv $TMP/live2 $TMP/live
echo "look-alike containers (compose labels, not made by compose): ${LOOKALIKE:-none}"

# First dry run 2026-12-18 14:30: drift on tor-browser + tor-proxy (both network_mode
# service:gluetun-tor, created 12-17 05:38/06:03). Cause not proven: tor-browser's image tag was
# edited 16.0.1 -> latest in the uncommitted compose diff (running image is already :latest);
# tor-proxy shows no compose edit. Explained 16:15 (see the network-mode override above):
# a hashing artefact, not a real change. Any other drift still makes --apply refuse.
DRIFT=$(join $TMP/b $TMP/live | awk '$2!=$3{print $1}' | tr '\n' ' ')
if [ "$MODE" = "--undo" ]; then DRIFT=""; fi
echo "services in config: $(wc -l < $TMP/b); drift (would change beyond labels): ${DRIFT:-none}"
echo "not running yet (would be created): $(join -v1 $TMP/b $TMP/live | cut -d' ' -f1 | tr '\n' ' ')"
echo "labels change hash on: $(join $TMP/b $TMP/l | awk '$2!=$3' | wc -l) services"

case "$MODE" in
  dry) echo "dry run: nothing changed"; exit 0 ;;
  --apply)
    [ -n "$DRIFT" ] && { echo "REFUSED: drift on $DRIFT; apply or revert those compose edits first"; exit 2; }
    [ -n "$LOOKALIKE" ] && { echo "REFUSED: look-alike containers $LOOKALIKE; wait until they are gone"; exit 4; }
    [ "$(date +%H)" -lt 22 ] && [ "$(date +%H)" -gt 5 ] && { echo "REFUSED: run between 22:00 and 06:00"; exit 3; }
    /home/user/bin/dc -f docker-compose.yml -f docker-compose.labels.yml $PARGS up -d ;;
  --undo)
    /home/user/bin/dc $PARGS up -d ;;
  *) echo "unknown mode $MODE"; exit 1 ;;
esac
sleep 60
echo "unhealthy after: $(docker ps --filter health=unhealthy --format '{{.Names}}' | tr '\n' ' ')"
echo "empty home.route: $(docker ps --filter label=com.docker.compose.project=nuc-homelab --format '{{.Names}} {{.Label "home.route"}}' | awk 'NF==1' | tr '\n' ' ')"
