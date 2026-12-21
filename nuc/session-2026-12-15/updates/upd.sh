#!/bin/bash
# upd.sh (2026-12-15) - update ONE compose service with rollback. Usage: upd.sh <compose-cmd> <service> <container>
#   compose-cmd: "dc" (~/nuc-homelab via ~/bin/dc) | "logging" (~/nuc-homelab/logging under pass run)
# Steps: tag the running image as <repo>:rb-1215, pull, up -d --no-deps, wait up to 120 s for healthy
# (or running with no new restarts for 30 s when there is no healthcheck). On failure: re-tag the old image
# id to the image ref, recreate, report ROLLED-BACK. Prints one result line.
set -u
cmd=$1 svc=$2 ctr=$3
case $cmd in
  dc) C() { /home/user/bin/dc "$@"; } ;;
  logging) C() { cd /home/user/nuc-homelab/logging && /home/user/bin/pass run --env-file .env -- docker compose "$@"; } ;;
esac
ref=$(docker inspect -f '{{.Config.Image}}' "$ctr") || { echo "$ctr: not found"; exit 1; }
old=$(docker inspect -f '{{.Image}}' "$ctr")
repo=${ref%:*}; [ "$repo" = "$ref" ] && repo=$ref
docker tag "$old" "$repo:rb-1215"
C pull -q "$svc" >/dev/null 2>&1 || { echo "$ctr: PULL FAILED (unchanged)"; exit 1; }
new=$(docker image inspect -f '{{.Id}}' "$ref")
if [ "$new" = "$old" ]; then echo "$ctr: already newest"; exit 0; fi
C up -d --no-deps "$svc" >/dev/null 2>&1
# compose sometimes keeps the old container ("Running") after a pull (seen 12-15 on caddy-nuc, download-scan):
[ "$(docker inspect -f '{{.Image}}' "$ctr")" = "$new" ] || C up -d --no-deps --force-recreate "$svc" >/dev/null 2>&1
[ "$(docker inspect -f '{{.Image}}' "$ctr")" = "$new" ] || { echo "$ctr: NOT RECREATED (still old image; check profiles)"; exit 2; }
ok=0
for i in $(seq 1 24); do
  sleep 5
  st=$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} {{.RestartCount}}' "$ctr" 2>/dev/null)
  set -- $st
  if [ "$1" = running ] && [ "$2" = healthy ]; then ok=1; break; fi
  if [ "$1" = running ] && [ "$2" = none ] && [ "$i" -ge 6 ] && [ "$3" = 0 ]; then ok=1; break; fi
  [ "$2" = unhealthy ] && break
done
if [ $ok = 1 ]; then echo "$ctr: UPDATED ${old:7:12} -> ${new:7:12} ($st)"; exit 0; fi
docker logs --tail 15 "$ctr" > "/tmp/upd-$ctr.log" 2>&1
docker tag "$old" "$ref"; C up -d --no-deps "$svc" >/dev/null 2>&1
echo "$ctr: ROLLED-BACK to ${old:7:12} (was: $st; logs /tmp/upd-$ctr.log)"; exit 2
