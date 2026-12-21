#!/usr/bin/env bash
# drill_t0003.sh - one-off restore drill for P1-BAK-find-recover-rebuild-script-config-lost (2026-12-01 autopilot).
# Restores the files this ticket restored or changed from the newest NAS Kopia home snapshot into the FIXED
# RAM folder /dev/shm/drill-t0003 and compares sha256 with the expected copy. Same container recipe as
# ~/bin/restore-drill.sh (k function). Prints names + OK/MISMATCH only; the Kopia password is never printed.
set -uo pipefail
STAGE=/dev/shm/drill-t0003
CFG=/home/user/.config/kopia-nuc
UIDGID="$(id -u):$(id -g)"
KOPIA_PASSWORD="$(/home/user/bin/pass item view --vault-name "Keys" --item-title "KapiaUi repository" --field password)"
export KOPIA_PASSWORD
if [ -e /dev/shm/drill-t0003 ]; then trash-put /dev/shm/drill-t0003; fi
mkdir -m 700 "$STAGE"
k() {
  docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
    -v /usr/bin/kopia:/kopia:ro -v nas_computer_backup:/repo -v "$CFG":/cfg -v "$STAGE":/restore \
    --entrypoint /kopia caddy:latest --config-file=/cfg/repository.config --log-dir=/cfg/logs "$@"
}
read -r ROOT START < <(k snapshot list server@nuc:/data/home-server --json | python3 -c '
import json, sys
s = json.load(sys.stdin)[-1]
print(s["rootEntry"]["obj"], s["startTime"][:19])')
echo "snapshot start (UTC): $START"
# path in snapshot | expected copy (live, or the pre-change archive copy for files changed today)
CHECKS=(
  "stack-ensure.sh|/home/user/stack-ensure.sh"
  "weather-validation-src/weather-validation/compose.yml|/home/user/weather-validation-src/weather-validation/compose.yml"
  "weather-validation-src/weather-validation/compose.restart.snippet.yml|/home/user/weather-validation-src/weather-validation/compose.restart.snippet.yml"
  "repos/jasons-site.git/HEAD|/home/user/repos/jasons-site.git/HEAD"
  "share-src/README.txt|/home/user/share-src/README.txt"
  "learning-src/break_finder.py|/home/user/archive/2026-12-01/break_finder.py.before-known-ok"
  "bin/vault-mirror.sh|/home/user/archive/2026-12-01/vault-mirror.sh.before-tickets"
)
ok=0; bad=0; n=0
for c in "${CHECKS[@]}"; do
  p="${c%%|*}"; want="${c#*|}"; n=$((n+1))
  if ! k snapshot restore "$ROOT/$p" "/restore/f$n" >/dev/null 2>&1; then echo "RESTORE FAILED  $p"; bad=$((bad+1)); continue; fi
  docker run --rm -v "$STAGE":/restore --entrypoint chown caddy:latest -R "$UIDGID" /restore
  if [ "$(sha256sum < "$STAGE/f$n")" = "$(sha256sum < "$want")" ]; then echo "OK        $p"; ok=$((ok+1))
  else echo "MISMATCH  $p"; bad=$((bad+1)); fi
done
trash-put /dev/shm/drill-t0003
echo "drill: $ok/$n OK, $bad failed"
