#!/usr/bin/env bash
# test_reserve.sh (2026-12-06 autopilot): build SRC into a throw-away image, run two sandboxes whose reserve makes
# only ~400 MB look free, run test_reserve.py, remove the sandboxes. Never touches the live intake.
#   bash test_reserve.sh SRC TAG
set -u
SRC=$1; TAG=$2
IMG=intake-sandbox:reserve-$TAG
B=/home/user/sandbox/reserve-data-$TAG
K=sbx-test-key-reserve
export INTAKE_KEY=$K
mkdir -p $B/s/unsorted $B/m/unsorted
cd "$SRC" || exit 1
docker build -q -t $IMG . >/dev/null || { echo "BUILD FAILED"; exit 1; }
FREE_MB=$(( $(df --output=avail -B1M $B | tail -1) ))
RES=$(( FREE_MB - 400 ))
echo "free ${FREE_MB} MB, reserve set to ${RES} MB"
for n in sbx-rs-s sbx-rs-m; do docker rm -f $n >/dev/null 2>&1; done
E="-e INTAKE_KEY=$K -e INTAKE_ALLOWED_PEERS=127.0.0.1,172.17.0.1 -e LLM_BASE=http://10.255.255.1 -e INTAKE_LLM_TIMEOUT=2 -e PENDING_ROOT=/srv/unsorted/.pending -e INTAKE_MAX_MB=10240 -e INTAKE_RESERVE_MB=$RES -e INTAKE_TOKEN=t-reserve -e AUTH_LEVELS_URL=http://10.255.255.1/auth/levels -e GOTENBERG_URL=http://10.255.255.1:3000 -v $HOME/.config/drop/drop.toml:/config/drop.toml:ro"
docker run -d --name sbx-rs-s -p 127.0.0.1:18231:8100 $E -v $B/s/unsorted:/srv/unsorted $IMG >/dev/null
docker run -d --name sbx-rs-m -p 127.0.0.1:18232:8100 $E -v $B/m/unsorted:/srv/unsorted $IMG >/dev/null
sleep 6
python3 /home/user/sandbox/test_reserve.py http://127.0.0.1:18231 http://127.0.0.1:18232
rc=$?
docker logs sbx-rs-m 2>&1 | grep -iE "traceback|error" | tail -5
for n in sbx-rs-s sbx-rs-m; do docker rm -f $n >/dev/null 2>&1; done
echo "sandboxes removed rc=$rc"
