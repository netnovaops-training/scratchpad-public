#!/usr/bin/env bash
# SWAP-write-check.sh - put the Telegram/mail write-grant check live (P2-DB-novashare-finish-phase-4-boilerplate-others,
# built + tested in ~/sandbox/p4-write-check 2026-12-10 by the autopilot; NOT run by it: authorization change).
# Tested: test_write_check 9/9 on the patched copy (5 FAIL on the live code = the gap), test_t0927s3, test_t0962,
# test_t0962b, test_rescan, test_capture, test_jobs ALL PASS.
# Undo: docker tag nuc-homelab-intake:before-writecheck nuc-homelab-intake:latest, copy
#       ~/archive/2026-12-10/p4-write-check/app.py.before back to ~/nuc-homelab/intake/app.py, ~/bin/dc up -d intake
set -euo pipefail
LIVE=/home/user/nuc-homelab/intake
SBX=/home/user/sandbox/p4-write-check/intake
ARC=/home/user/archive/2026-12-10/p4-write-check
# the live app.py must still be the one the sandbox was patched from, or the patch would undo newer work
cmp -s "$LIVE/app.py" "$ARC/app.py.before" || { echo "live app.py changed since 2026-12-10: re-run the patch on a fresh copy"; exit 1; }
docker tag nuc-homelab-intake:latest nuc-homelab-intake:before-writecheck
cp "$SBX/app.py" "$LIVE/app.py"
cp "$SBX/test_write_check.py" "$LIVE/test_write_check.py"
cd /home/user/nuc-homelab && /home/user/bin/dc up -d --build intake
for i in $(seq 1 30); do
  s=$(docker inspect -f '{{.State.Health.Status}}' intake 2>/dev/null || echo none)
  [ "$s" = healthy ] && break; sleep 2
done
echo "intake health: $s"
docker exec intake python -c "import app; print('write_check' , hasattr(app, '_write_check'), 'emails_of', hasattr(app, '_emails_of'))"
echo "undo: docker tag nuc-homelab-intake:before-writecheck nuc-homelab-intake:latest; cp $ARC/app.py.before $LIVE/app.py; cd ~/nuc-homelab && ~/bin/dc up -d intake"
