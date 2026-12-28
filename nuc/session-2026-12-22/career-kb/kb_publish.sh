#!/bin/bash
# kb_publish.sh REPO "message" (NUC): check, commit when something changed, push to Gitea. One lock, one writer.
set -euo pipefail
exec 9>/tmp/kb-publish.lock; flock -w 120 9
trap 'echo "Career KB publish failed for '"$1"' (line $LINENO). Log: ~/career-kb-tools/daily.log" >> "$HOME/career.alert"' ERR   # mailed at 5:20
cd "$HOME/$1"; python3 "$HOME/career-kb-tools/kb_check.py" "$PWD"
git add -A; if ! git diff --cached --quiet; then git commit -qm "$2"; fi
if [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ]; then echo "nothing new"; exit 0; fi   # also catches a push that failed last time
git push -q origin HEAD:main; echo "pushed $(git rev-parse --short HEAD)"
