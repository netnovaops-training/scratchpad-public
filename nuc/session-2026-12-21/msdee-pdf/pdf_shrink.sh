#!/bin/sh
# pdf_shrink.sh (2026-12-21, ticket 1412): one shrink run on the NUC. Cron nightly 01:30; by hand: pdf_shrink.sh run --limit 20
# Starts the Stirling worker (login off, NO published port, internal network shrink-net, 3 GB cap) only for the
# run, runs pdf_shrink.py in a throwaway paperless-ngx container as uid 1000 with host paths at the same paths
# (library mounted READ-ONLY: this step never changes the library), then stops the worker again.
# One run at a time (flock). Args pass through: scan | run [--limit N] [--class text|mixed|scan] | report
set -eu
exec 9>/home/user/shrink/.lock
flock -n 9 || { echo "another shrink run is going"; exit 0; }
STIRLING_IMG=$(docker inspect nuc-homelab-stirling-pdf-1 --format '{{.Image}}')
docker network inspect shrink-net >/dev/null 2>&1 || docker network create --internal shrink-net >/dev/null
if [ "${1:-}" = run ]; then
  docker rm -f stirling-worker >/dev/null 2>&1 || true
  docker run -d --name stirling-worker --network shrink-net --memory 3g --cpus 6 \
    -e DOCKER_ENABLE_SECURITY=false -e SECURITY_ENABLELOGIN=false "$STIRLING_IMG" >/dev/null
  trap 'docker rm -f stirling-worker >/dev/null 2>&1 || true' EXIT
  i=0; until docker run --rm --network shrink-net curlimages/curl -sf -o /dev/null http://stirling-worker:8080/api/v1/info/status; do
    i=$((i+1)); [ $i -gt 30 ] && { echo "stirling worker did not start"; exit 1; }; sleep 5; done
fi
docker run --rm --name shrink-runner --network shrink-net --user 1000:1000 -e HOME=/tmp --cpus 8 --memory 4g \
  -v /home/user/shrink:/home/user/shrink \
  -v /home/user/documents:/home/user/documents:ro \
  -v /mnt/vault/drive:/mnt/vault/drive:ro \
  --entrypoint python3 ghcr.io/paperless-ngx/paperless-ngx:latest /home/user/shrink/pdf_shrink.py "$@"
