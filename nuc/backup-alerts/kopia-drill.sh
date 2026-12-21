#!/usr/bin/env bash
# kopia-drill.sh - restore drill for P2-BAK-alert-backup-skipped-fails (autopilot 2026-12-04).
# Restores one folder of a NUC home snapshot into ~/restore-staging/drill-<date>/ (Kopia ignores
# /restore-staging, so the drill is never backed up) and diffs it against the live folder.
# Same container recipe as ~/bin/kopia-nuc.sh k(), plus one writable /out mount. Read-only on the repo.
# The repository password comes from Proton Pass like kopia-nuc.sh does; it is never printed.
# Usage: kopia-drill.sh SNAPSHOT_ID SUBDIR     e.g. kopia-drill.sh k4dec9a9c8fdd506078d60c7fdaf23977 bin
set -euo pipefail
SNAP="$1"; SUB="$2"
CFG=/home/user/.config/kopia-nuc
OUT="/home/user/restore-staging/drill-$(date -u +%Y%m%d-%H%M)"
mkdir -p "$OUT"
KOPIA_PASSWORD="$(/home/user/bin/pass item view --vault-name "Keys" --item-title "KapiaUi repository" --field password)"
export KOPIA_PASSWORD
docker run --rm -e KOPIA_PASSWORD -e KOPIA_CHECK_FOR_UPDATES=false \
  -v /usr/bin/kopia:/kopia:ro -v nas_computer_backup:/repo -v "$CFG":/cfg -v "$OUT":/out \
  --entrypoint /kopia caddy:latest \
  --config-file=/cfg/repository.config --log-dir=/cfg/logs \
  restore "$SNAP/$SUB" "/out/$SUB" --no-ignore-permission-errors 2>&1 | tail -3
echo "RESTORED_TO $OUT/$SUB"
echo "FILES restored: $(find "$OUT/$SUB" -type f | wc -l)  live: $(find "/home/user/$SUB" -type f | wc -l)"
# Files changed after the snapshot time show up here; that is expected, not a restore fault.
diff -rq "$OUT/$SUB" "/home/user/$SUB" | head -20 || true
echo "DIFF_LINES $(diff -rq "$OUT/$SUB" "/home/user/$SUB" | wc -l || true)"
