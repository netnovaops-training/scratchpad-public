#!/bin/sh
# regress.sh - run every intake test_*.py (not the browser ones) against two code folders and print exit codes.
#   sh regress.sh <old-dir> <new-dir> <image>
# The tests import app.py etc. from their own folder (sys.path), so the FOLDER is what is compared; both are
# mounted read-only. A file that passes in old and fails in new is a regression.
old=$1; new=$2; img=$3
run() { timeout 240 docker run --rm --user 1000:1000 -e TMPDIR=/tmp -v "$1":/t:ro -w /t --entrypoint python "$img" "$2" >/dev/null 2>&1; echo $?; }
cd "$new" || exit 2
for t in test_*.py; do
  case $t in test_browser.py|*_pw.py) continue;; esac
  if [ -f "$old/$t" ]; then o=$(run "$old" "$t"); else o=-; fi
  n=$(run "$new" "$t")
  flag=""; [ "$o" = 0 ] && [ "$n" != 0 ] && flag="  <-- REGRESSION"
  echo "$t old=$o new=$n$flag"
done
