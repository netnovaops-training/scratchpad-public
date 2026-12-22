#!/usr/bin/env bash
# test_work.sh [WORK_SCRIPT] [GROUP] - checks `work` test/save/revert/upload (default: the script beside this file).
# Runs in its own mktemp folder with its own HOME, throwaway repos and a stub rclone: no network, no real project touched.
# The groups revert, tested, dated and drive run at the same time (separate folders); name one to run only that.
# Exit 0 = all passed. Written 2026-12-22 for P1-OPS-one-universal-project-folder-per-device (review findings 1-4).
# Proof that it covers the bugs: against the scripts from before that day it must report FAIL lines.
set -u
w=$(realpath "${1:-$(dirname "$0")/work}"); group=${2:-}
if [ -z "$group" ]; then
  pids=(); for g in revert tested dated drive; do bash "$0" "$w" "$g" & pids+=($!); done
  rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done; exit $rc
fi
t=$(mktemp -d); bad=0
unset GITEA_TOKEN WORK_TOKEN_ENV WORK_IN_PASS
export HOME=$t/home WORK_CONF=$t/conf
mkdir -p "$HOME" "$t/projects"
cat > "$t/conf" <<EOF
WORK_DEVICE=testdev
WORK_PROJECTS=$t/projects
WORK_GITEA=bare
WORK_STATE=$t/state
WORK_DRIVE=stub:
WORK_PASS_CMD='printf %040d 0'
WORK_RCLONE=$t/rclone
WORK_FILTER=$t/filter
WORK_EXTRA=$t/no-extra
EOF
: > "$t/filter"
git config --global user.name t; git config --global user.email t@t.local; git config --global core.autocrlf false
# stub rclone: records the verb, and answers like rclone when STUB_LIMIT is set (delete limit reached, exit 7)
cat > "$t/rclone" <<'EOF'
#!/usr/bin/env bash
[ "$1" = obscure ] && { cat; exit 0; }
echo "$*" >> "$STUB_CALLS"
log=; while [ $# -gt 0 ]; do [ "$1" = --log-file ] && log=$2; shift; done
if [ -n "${STUB_LIMIT:-}" ] && ! tail -1 "$STUB_CALLS" | grep -q '^copy '; then
  echo "2026/12/22 00:00:00 ERROR : x: --max-delete threshold reached" >> "$log"; exit 7; fi
exit 0
EOF
chmod +x "$t/rclone"; export STUB_CALLS=$t/calls; : > "$STUB_CALLS"
# is NAME CONDITION...: one PASS/FAIL line for a shell test
is() { local n=$1; shift; if "$@" > /dev/null 2>&1; then echo "PASS $n"; else echo "FAIL $n"; bad=1; fi; }
has() { [ "$(cat "$1" 2>/dev/null)" = "$2" ]; }
# fresh NAME: a new project with one commit whose tests pass while app.txt does not say "broken"
fresh() { p=$t/projects/$1; git init -q "$p"; echo v1 > "$p/app.txt"; echo '! grep -q broken app.txt' > "$p/.work-test"
  git -C "$p" add -A; git -C "$p" commit -qm one; }
run() { bash "$w" "$@" > "$t/out" 2>&1; }

group_revert() {
fresh secretfile; run test secretfile
echo broken > "$p/app.txt"; echo KEY=1 > "$p/.env"; echo new > "$p/new.txt"; mkdir "$p/sub"; echo n > "$p/sub/deep file.txt"
run revert secretfile --yes; rc=$?
is "1a revert works with an unsaved .env present" [ $rc = 0 ]
is "1b the .env that was never saved is still there" has "$p/.env" KEY=1
is "1c saved new files are removed" [ ! -e "$p/new.txt" -a ! -e "$p/sub/deep file.txt" ]
is "1d app.txt is back" has "$p/app.txt" v1
is "1e the save names the skipped file" grep -q '\.env' "$t/state/work.log"

fresh trackedsecret; echo A=1 > "$p/.env"; git -C "$p" add -f .env; git -C "$p" commit -qm env; run test trackedsecret
echo A=2 > "$p/.env"; echo broken > "$p/app.txt"
run revert trackedsecret --yes; rc=$?
is "1f revert stops when a tracked file could not be saved" [ $rc != 0 ]
is "1g and changes nothing" has "$p/.env" A=2
is "1h not even the other files" has "$p/app.txt" broken

fresh ignored; echo old > "$p/local.cfg"; git -C "$p" add -A; git -C "$p" commit -qm cfg; run test ignored
git -C "$p" rm -q --cached local.cfg; echo local.cfg > "$p/.gitignore"; git -C "$p" add .gitignore; git -C "$p" commit -qm ignore
echo mine > "$p/local.cfg"; run revert ignored --yes; rc=$?
is "1i revert stops before overwriting an ignored file" [ $rc != 0 ]
is "1j the ignored file is untouched" has "$p/local.cfg" mine
}

group_tested() {
fresh tested; echo tested-good > "$p/app.txt"; echo extra > "$p/extra.txt"; head0=$(git -C "$p" rev-parse HEAD); run test tested
echo broken > "$p/app.txt"; rm -f "$p/extra.txt"; run test tested; run revert tested --yes
is "2a revert returns the tested edits, not the old commit" has "$p/app.txt" tested-good
is "2b a new file that was part of the test comes back" has "$p/extra.txt" extra
is "2c the branch did not move" [ "$(git -C "$p" rev-parse HEAD)" = "$head0" ]
is "2d the tested edits show as unsaved work" grep -q app.txt <(git -C "$p" status --porcelain)
}

group_dated() {
fresh dated; b=$HOME/.wip/dated.git; echo one > "$p/app.txt"; run save dated; sleep 1
echo two > "$p/app.txt"; run save dated; sleep 1; run save dated
refs=$(git -C "$b" for-each-ref --format='%(refname)' 'refs/wip/**' | grep '/at/')
is "3a two different states, two dated saves (an unchanged one adds none)" [ "$(grep -c . <<< "$refs")" = 2 ]
is "3b the older state can still be read" [ "$(git -C "$b" show "$(head -1 <<< "$refs"):app.txt" 2>/dev/null)" = one ]
}

group_drive() {
fresh drive; run upload drive
is "4a a normal upload is a sync with a delete limit" grep -q '^sync .*--max-delete 100' "$STUB_CALLS"
: > "$STUB_CALLS"; STUB_LIMIT=1 run upload drive; rc=$?
is "4b reaching the limit is a failure" [ $rc != 0 ]
: > "$STUB_CALLS"; run upload drive; rc=$?
is "4c the next run only copies, deletes nothing, still fails" [ $rc != 0 -a "$(grep -c '^copy ' "$STUB_CALLS")" = 1 -a "$(grep -c '^sync ' "$STUB_CALLS")" = 0 ]
: > "$STUB_CALLS"; WORK_MAX_DELETE=5000 run upload drive; rc=$?
is "4d a limit set by hand clears the hold" [ $rc = 0 -a "$(grep -c '^sync .*--max-delete 5000' "$STUB_CALLS")" = 1 ]
: > "$STUB_CALLS"; run upload drive; rc=$?
is "4e and the run after that is normal again" [ $rc = 0 -a "$(grep -c '^sync .*--max-delete 100' "$STUB_CALLS")" = 1 ]
mkdir "$t/projects/empty"; : > "$STUB_CALLS"; run upload empty; rc=$?
is "4f an empty folder is never sent" [ $rc != 0 -a ! -s "$STUB_CALLS" ]
}

"group_$group"
echo "temp folder ($group): $t"
exit $bad
