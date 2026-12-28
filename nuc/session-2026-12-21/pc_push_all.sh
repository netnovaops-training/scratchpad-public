#!/usr/bin/env bash
# pc_push_all.sh LIST: wip_push.sh for every "path|gitea-repo" line. Run inside pass-cli run (GITEA_TOKEN).
S=$(dirname "$0")
while IFS='|' read -r p r; do
  [ -n "$p" ] || continue
  bash "$S/wip_push.sh" "$p" "https://example.com/git/Jason/$r.git" pc < /dev/null 2>&1 | sed "s#^#[$r] #"
done < "$1"
