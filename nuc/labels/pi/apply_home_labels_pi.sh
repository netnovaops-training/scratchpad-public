#!/bin/sh
# apply_home_labels_pi.sh - apply the draft home.* labels to every compose project on the Pi 5,
# safely, at a quiet time. Pi copy of NUC bin/apply_home_labels.sh.
#
# Ticket: P2-OPS-give-container-home-labels-list-services (Pi apply step).
# Lives at:  Pi ~/bin/apply_home_labels_pi.sh   (copy: D:/scratchpad/nuc/labels/pi/)
# Usage:  apply_home_labels_pi.sh          dry run: checks only, changes nothing
#         apply_home_labels_pi.sh --apply  recreate the containers with the labels (22:00-06:00 only)
#         apply_home_labels_pi.sh --undo   recreate them without the labels files (rollback)
#
# The six file sets (each must be run as the set the container was created with; an override that
# names a service missing from its set fails, which is why ~/stack has three labels files):
#   alex    ~/stack   compose.yml + compose-download.yml + labels-core.yml + labels-download.yml (via ~/bin/dc-stack)
#   alex    ~/stack   compose.yml + compose-music.yml + labels-music.yml          (navidrome only)
#   gotenberg, alloy, sharedrive: compose file + docker-compose.labels.yml
#   deploy    ~/secrets-page/deploy: pass run web.refs.env + --env-file web.env (DEPLOY.md step 5)
#
# Drift check (2026-12-18 20:15, autopilot, before any apply): base `config --hash` equals the live
# com.docker.compose.config-hash label on all 17 services, so labels are the only change. Same
# false alarm as on the NUC: metube, firefox, ctrld, qbittorrent use network_mode "service:gluetun";
# compose stores the hash after resolving that to "container:<gluetun id>", so the plain hash
# differs. With a temp override (container:<id>) all four matched. The override is used for
# hashing only, never for up -d. First try also showed false DRIFT on gotenberg/alloy/sharedrive:
# the com.docker.compose.working_dir label is EMPTY on these containers (compose 5.8), so lookups
# go by project + service label, not working_dir.
#
# Never prints secrets: only service names, hash verdicts and health states. Temp files live in
# a mktemp dir and hold hashes only.
set -eu
MODE=${1:-dry}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=/home/user/bin/pass
S=/home/user/stack
SP=/home/user/secrets-page/deploy
SREFS=/home/user/.secrets/secrets-page/web.refs.env
SENV=/home/user/.secrets/secrets-page/web.env

case $MODE in dry|--apply|--undo) ;; *) echo "usage: $0 [--apply|--undo]"; exit 2;; esac
if [ "$MODE" != dry ]; then
  h=$(date +%H)
  if [ "$h" -lt 22 ] && [ "$h" -ge 6 ]; then
    echo "refused: --apply/--undo only between 22:00 and 06:00 (now $(date +%H:%M))"; exit 3
  fi
fi

# Hashing override for services sharing gluetun's network (see header).
NETOVR=$TMP/netmode.yml
gid=$(docker ps -q --no-trunc --filter label=com.docker.compose.project=alex \
        --filter label=com.docker.compose.service=gluetun | head -1)
echo "services:" > "$NETOVR"
for s in $(grep -B60 'network_mode: "service:gluetun"' $S/compose-download.yml | \
           grep -o '^  [a-z0-9_-]*:' | tr -d ' :' | sort -u); do
  [ -n "$gid" ] && printf '  %s:\n    network_mode: "container:%s"\n' "$s" "$gid" >> "$NETOVR"
done

# compose <set> <args...>: run docker compose for one file set, in its folder, with its secrets.
compose() {
  set_=$1; shift
  case $set_ in
    dl)    cd $S && $PASS run --env-file $S/secrets.refs -- docker compose -p alex -f compose.yml -f compose-download.yml "$@" ;;
    music) cd $S && $PASS run --env-file $S/secrets.refs -- docker compose -p alex -f compose.yml -f compose-music.yml "$@" ;;
    gotenberg) cd /home/user/gotenberg && docker compose -f compose.yml "$@" ;;
    alloy)     cd /home/user/alloy && docker compose -f compose.yml "$@" ;;
    sharedrive) cd /home/user/sharedrive && docker compose -f docker-compose.yml "$@" ;;
    secrets)   cd $SP && $PASS run --env-file $SREFS -- docker compose --env-file $SENV -f docker-compose.yml "$@" ;;
  esac
}
labels_of() {
  case $1 in
    dl) echo "-f labels-core.yml -f labels-download.yml" ;;
    music) echo "-f labels-music.yml" ;;
    *) echo "-f docker-compose.labels.yml" ;;
  esac
}
proj_of() { case $1 in dl|music) echo alex;; secrets) echo deploy;; *) echo "$1";; esac; }
SETS="dl music gotenberg alloy sharedrive secrets"

drift=0; total=0
for set_ in $SETS; do
  p=$(proj_of $set_)
  # hashes go to files from inside the compose call: pass run masks output it thinks is secret
  # (seen on the NUC 12-18), so never parse its stdout for anything but service/hash pairs.
  compose $set_ -f "$NETOVR" config --hash "*" > "$TMP/base.$set_" 2>/dev/null || \
    compose $set_ config --hash "*" > "$TMP/base.$set_"
  # The music set also contains every compose.yml service (n8n, kuma, ...). Those belong to the
  # dl set; recreating them from the music set would drop their labels-core labels and change
  # their config_files label. Found in the first dry run 2026-12-18 20:15 (21 "services" counted
  # for 17 containers). So the music set keeps only services defined in compose-music.yml.
  if [ "$set_" = music ]; then
    grep -o '^  [a-z0-9_-]*:' $S/compose-music.yml | tr -d ' :' > "$TMP/only"
    grep -wFf "$TMP/only" "$TMP/base.music" > "$TMP/b" || true; mv "$TMP/b" "$TMP/base.music"
  fi
  compose $set_ $(labels_of $set_) config -q || { echo "FAIL: $set_ labels config invalid"; exit 4; }
  while read svc h; do
    live=$(docker ps -a --filter "label=com.docker.compose.project=$p" \
             --filter "label=com.docker.compose.service=$svc" \
             --format '{{.Label "com.docker.compose.config-hash"}}' | head -1)
    [ -z "$live" ] && continue            # service not running in this set (e.g. navidrome in dl)
    total=$((total+1))
    if [ "$live" != "$h" ]; then echo "DRIFT: $set_/$svc"; drift=$((drift+1)); fi
  done < "$TMP/base.$set_"
done
echo "checked $total running services, drift $drift"
if [ "$drift" -gt 0 ] && [ "$MODE" = --apply ]; then
  echo "refused: something besides labels would change; explain the drift first"; exit 5
fi
[ "$MODE" = dry ] && { echo "dry run: nothing changed"; exit 0; }

for set_ in $SETS; do
  p=$(proj_of $set_)
  svcs=$(docker ps --filter "label=com.docker.compose.project=$p" --format '{{.Label "com.docker.compose.service"}}' | sort -u)
  # only services this set defines (navidrome belongs to music, not dl)
  run=$(awk '{print $1}' "$TMP/base.$set_" | while read x; do
          echo "$svcs" | grep -qx "$x" && printf ' %s' "$x"; done)
  [ -z "$run" ] && continue
  if [ "$MODE" = --apply ]; then
    echo "== $set_: up -d$run"; compose $set_ $(labels_of $set_) up -d --no-deps $run
  else
    echo "== $set_: undo$run"; compose $set_ up -d --no-deps $run
  fi
done
sleep 30
echo "== health"
docker ps --format '{{.Names}}\t{{.Status}}\t{{.Label "home.route"}}'
echo "== no route:"
docker ps --format '{{.Names}} {{.Label "home.route"}}' | awk 'NF==1{print "  ", $1}'
