#!/usr/bin/env bash
# auditfix-test.sh - build the Abyss test image from ~/sandbox/abyss-auditfix/abyss and run the 4 server suites
# (audit 2026-11-24 fix batch). Never touches live: image tag abyss-auditfix-test only.
#   bash ~/sandbox/abyss-auditfix/auditfix-test.sh
set -uo pipefail
D=~/sandbox/abyss-auditfix/abyss
docker build -q --target test -t abyss-auditfix-test "$D" >/dev/null || { echo "build failed"; exit 1; }
for t in test_abyss.py test_album.py test_share.py test_trim.py; do
  out=$(docker run --rm abyss-auditfix-test python "$t" 2>&1)
  echo "$t: $(echo "$out" | grep -c '^PASS') pass, $(echo "$out" | grep -c '^FAIL') fail, last: $(echo "$out" | tail -1)"
  echo "$out" | grep -E '^FAIL|Traceback|Error' | head -20 | sed 's/^/    /'
done
