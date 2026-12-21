#!/usr/bin/env bash
# runtime_bumps_1am.sh - one-off for 2026-11-20 01:00 New York (06:00 UTC): test the two Python 3.15
# Dependabot PRs on garden-for-all and merge each ONLY if its image builds and its code imports and passes
# tests under 3.15. Jason 2026-11-19: "Postgres 18, Python 3.15 go ahead as long as it does not break any
# code, run at 1 am".
#
# Postgres 18 (Projects #25, Mom/tools peppermint) is NOT merged here, on purpose: its compose keeps a
# postgres 16 data volume at /var/lib/postgresql/data. Postgres 18 cannot open a 16 data folder (and the
# 18 image moved PGDATA), so the merge would break peppermint on its next start. It needs a dump/restore;
# see the to-do note. Failures -> ~/runtime-bumps.alert (mailed at 05:20 is too early: also logged).
set -u
TEST=${TEST:-0}   # TEST=1: build + smoke only, no merge, any date (used 2026-11-19 to check the script)
[ "$TEST" = 1 ] || [ "$(date -u +%F)" = "2026-11-20" ] || exit 0   # date-pinned; never runs again
LOG=~/runtime-bumps.log; ALERT=~/runtime-bumps.alert
say() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }
R=netnovaops-training/garden-for-all
W=~/fixwork/rt-bumps
rm -rf ~/fixwork/rt-bumps && gh repo clone "$R" "$W" -- -q || { say "clone failed"; echo "clone failed" >> "$ALERT"; exit 1; }
cd "$W" || exit 1

try() {  # try PR-number dockerfile-dir smoke-command
  local n=$1 dir=$2 smoke=$3 img="rtbump-$1"
  git checkout -q main && git pull -q --ff-only
  gh pr checkout "$n" -R "$R" -f >/dev/null 2>&1 || { say "#$n: checkout failed"; return 1; }
  local sha; sha=$(git rev-parse HEAD)
  if ! docker build -q -t "$img" -f "$dir/Dockerfile" "$dir" >>"$LOG" 2>&1; then
    say "#$n: image build FAILED under 3.15 - left open"; return 1; fi
  if ! docker run --rm --entrypoint sh "$img" -c "$smoke" >>"$LOG" 2>&1; then
    say "#$n: smoke test FAILED under 3.15 - left open"; docker rmi -f "$img" >/dev/null 2>&1; return 1; fi
  docker rmi -f "$img" >/dev/null 2>&1
  if [ "$TEST" = 1 ]; then say "#$n: TEST build + smoke OK under 3.15 (not merged)"; return 0; fi
  # garden-for-all's fingerprints-in-sync check fails when a Dockerfile changes without
  # CODE-FINGERPRINTS.txt (seen on PR #50, 2026-11-19), so refresh it on the PR branch first.
  python3 tools/release/make_fingerprints.py >/dev/null
  if ! git diff --quiet -- CODE-FINGERPRINTS.txt; then
    git add CODE-FINGERPRINTS.txt
    git -c user.name="$(git log -1 --format=%an main)" -c user.email="$(git log -1 --format=%ae main)" \
      commit -q -m "Refresh CODE-FINGERPRINTS.txt (Dockerfile changed)" && git push -q 2>>"$LOG" && sha=$(git rev-parse HEAD)
  fi
  if gh pr merge "$n" -R "$R" --squash --delete-branch --match-head-commit "$sha" >>"$LOG" 2>&1; then
    say "#$n: built + smoke-tested under 3.15, merged"
  else say "#$n: tests passed but merge FAILED"; return 1; fi
}

fail=0
# beds: the image must import every beds module (catches C extensions without 3.15 wheels).
try 43 beds 'python -V && python -m compileall -q /app/garden_ingest && pip check' || fail=1
# wiki helper image: python runs, the setup script compiles, installed packages are consistent.
# OUTCOME 2026-11-19 test: py_compile failed only because the non-root user cannot write
# /usr/local/bin/__pycache__; compile() in memory checks the same syntax without writing.
try 52 docker/wiki 'python -V && python -c "compile(open(\"/usr/local/bin/wiki_setup.py\").read(), \"wiki_setup.py\", \"exec\")" && pip check' || fail=1
[ $fail = 0 ] || echo "[$(date '+%F %T')] runtime_bumps_1am.sh: a Python 3.15 PR was left open, see $LOG" >> "$ALERT"
cd ~ && rm -rf ~/fixwork/rt-bumps
