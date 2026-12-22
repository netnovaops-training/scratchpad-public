#!/usr/bin/env bash
# test_wip_push.sh [SCRIPT] - checks wip_push.sh (default: the one beside this file) against throwaway local repos.
# Uses only its own mktemp folder (left in the system temp folder, under 1 MB) and no network. Exit 0 = all passed.
# Cases: plain save; extra ref kept on the remote; local branch deleted since the last save; push refused (must FAIL).
# Written 2026-12-21 for P1-BAK-universal-save-google-drive-one-command.
set -u
s=$(realpath "${1:-$(dirname "$0")/wip_push.sh}"); t=$(mktemp -d); bad=0
unset GITEA_TOKEN
g() { git -C "$t/r" -c user.name=t -c user.email=t@t.local "$@"; }
# check NAME WANTED_EXIT_CODE: run the script once and compare its exit code
check() { bash "$s" "$t/r" "$t/remote.git" testdev > "$t/out" 2>&1; local rc=$?
  if [ "$rc" = "$2" ]; then echo "PASS $1"; else echo "FAIL $1: exit $rc, wanted $2: $(tail -1 "$t/out")"; bad=1; fi; }
git init -q --bare "$t/remote.git"; git init -q "$t/r"
# The PC sets core.hooksPath globally, which silently skips repo hooks: the refused-push case passed a push it should have
# blocked (seen 2026-12-21). So both repos name their own hooks folder.
git -C "$t/remote.git" config core.hooksPath "$t/remote.git/hooks"; g config core.hooksPath "$t/r/.git/hooks"
echo a > "$t/r/a"; g add a; g commit -qm one; g branch side; echo unsaved > "$t/r/b"
check "plain save" 0
ns=$(git -C "$t/remote.git" for-each-ref --format='%(refname)' 'refs/wip/' | sed -n 's#/head$##p')
g push -q "$t/remote.git" "HEAD:$ns/old/2026-01-01"
check "extra ref on the remote" 0
g branch -D side > /dev/null
check "local branch deleted" 0
[ "$(git -C "$t/remote.git" show "$ns/head:b")" = unsaved ] && echo "PASS unsaved file is in the snapshot" || { echo "FAIL snapshot content"; bad=1; }
git -C "$t/remote.git" rev-parse -q --verify "$ns/old/2026-01-01" > /dev/null && echo "PASS extra ref kept" || { echo "FAIL extra ref lost"; bad=1; }
printf '#!/bin/sh\nexit 1\n' > "$t/remote.git/hooks/pre-receive"; chmod +x "$t/remote.git/hooks/pre-receive"
echo changed > "$t/r/b"
check "refused push is reported" 2
echo "temp folder: $t"
exit $bad
